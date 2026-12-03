import numpy as np

from scripts import eval_scoreboard as sb

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
MIDDLE = "r1bqkb1r/pppp1ppp/2n2n2/4p3/4P3/2N2N2/PPPP1PPP/R1BQKB1R w KQkq - 4 4"


def material_evaluator(fens):
    """A perfectly calibrated evaluator: mover-relative material."""
    return np.array([float(sb.material(f)) for f in fens])


def test_removing_a_piece_changes_only_the_movers_own_piece_and_clears_castling_and_ep():
    removed = sb.remove_own_piece(sb.sanitize(START), "r")
    assert removed == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/1NBQKBNR w - - 0 1"
    black_to_move = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
    assert sb.remove_own_piece(sb.sanitize(black_to_move), "p") == "rnbqkbnr/1ppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b - - 0 1"
    assert sb.sanitize(black_to_move).split(" ")[2:4] == ["-", "-"]


def test_sanitize_gives_a_six_field_fen_because_the_engine_rejects_a_four_field_one():
    assert sb.sanitize("8/4r3/2R2pk1/6pp/3P4/6P1/5K1P/8 b - -") == "8/4r3/2R2pk1/6pp/3P4/6P1/5K1P/8 b - - 0 1"
    assert sb.sanitize("8/8/8/8/8/8/8/4K2k w KQ e3 5 9") == "8/8/8/8/8/8/8/4K2k w - - 5 9"
    assert sb.sanitize(START) == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w - - 0 1"


def test_removing_a_piece_the_mover_does_not_have_gives_none():
    assert sb.remove_own_piece("4k3/8/8/8/8/8/8/4K3 w - - 0 1", "q") is None


def test_material_is_relative_to_the_mover_and_piece_count_counts_kings():
    assert sb.material(START) == 0
    assert sb.material("4k3/8/8/8/8/8/8/Q3K3 w - - 0 1") == 900
    assert sb.material("4k3/8/8/8/8/8/8/Q3K3 b - - 0 1") == -900
    assert sb.piece_count(START) == 32


def test_a_calibrated_evaluator_passes_the_order_and_pawn_checks_with_exact_drops():
    probe = sb.removal_probe(material_evaluator, [sb.sanitize(MIDDLE)])
    assert {k: v["mean_drop"] for k, v in probe["pieces"].items()} == {"p": 100.0, "n": 320.0, "b": 330.0, "r": 500.0, "q": 900.0}
    assert probe["order_ok"] is True
    assert probe["pawn_wrong_sign_share"] == 0.0


def test_an_evaluator_that_values_a_rook_below_a_bishop_fails_the_order_check():
    def odd(fens):
        values = {"p": 100, "n": 320, "b": 330, "r": 300, "q": 900}
        out = []
        for f in fens:
            board = f.split(" ")[0]
            white = f.split(" ")[1] == "w"
            own = [c for c in board if c.isalpha() and c.isupper() == white]
            out.append(float(sum(values[c.lower()] for c in own if c.lower() in values)))
        return np.array(out)

    probe = sb.removal_probe(odd, [sb.sanitize(MIDDLE)])
    assert probe["order_ok"] is False


def test_an_evaluator_that_likes_losing_a_pawn_has_a_pawn_error_share():
    def pawn_hater(fens):
        return np.array([-float(f.split(" ")[0].count("P" if f.split(" ")[1] == "w" else "p")) for f in fens])

    probe = sb.removal_probe(pawn_hater, [sb.sanitize(MIDDLE)])
    assert probe["pawn_wrong_sign_share"] == 1.0


def test_the_side_to_move_term_is_the_sum_of_the_two_perspectives():
    def tempo_only(fens):
        return np.full(len(fens), 17.0)

    probe = sb.removal_probe(tempo_only, [sb.sanitize(MIDDLE)])
    assert probe["side_to_move_sum"] == 34.0


def test_noise_is_split_by_piece_count_phase_and_the_ratio_uses_the_matching_phase():
    full = sb.sanitize(START)                 # 32 pieces: the 28 plus and 24 plus phases
    few = "4k3/pppp4/8/8/8/8/PPPP4/4K3 w - - 0 1"   # 10 pieces: in no phase
    mid = "rnbqkb1r/pppppppp/8/8/8/8/PPPPPPPP/RNBQKB1R w - - 0 1"  # 28 pieces
    mid2 = "rnbqkb1r/pppppppp/8/8/8/8/PPPPPPPP/RNBQKB1R b - - 0 1"  # 28 pieces
    scores = {full: 0.0, mid: 10.0, mid2: 20.0, few: 500.0}
    noise = sb.noise_probe(lambda fens: np.array([scores[f] for f in fens]), [full, mid, mid2, few])
    assert noise["28_plus"] == {"rows": 3, "sd": 8.2}
    assert noise["24_plus"] == {"rows": 3, "sd": 8.2}
    # two rows are too few for an SD, so the 24 to 27 phase reports none instead of a number
    assert noise["24_27"] == {"rows": 0, "sd": None}
    removal = {"pieces": {"n": {"mean_drop": 82.0}, "r": {"mean_drop": 164.0}}}
    assert sb.ratios(removal, noise)["24_plus"] == {"knight_over_sd": 10.0, "rook_over_sd": 20.0}


def test_gates_are_marked_provisional_and_follow_the_stated_limits():
    removal = {"order_ok": True, "pawn_wrong_sign_share": 0.04}
    assert sb.gates(removal, {"24_plus": {"knight_over_sd": 1.5}}) == {
        "provisional": True, "piece_order": True, "pawn_error_under_limit": True, "knight_over_sd_at_least_min": True,
        "limits": {"pawn_error_max": 0.05, "knight_over_sd_min": 1.5, "phase": "24_plus"}}
    failing = sb.gates({"order_ok": False, "pawn_wrong_sign_share": 0.05}, {"24_plus": {"knight_over_sd": 1.49}})
    assert (failing["piece_order"], failing["pawn_error_under_limit"], failing["knight_over_sd_at_least_min"]) == (False, False, False)
    assert failing["provisional"] is True
