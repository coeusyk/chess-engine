"""Tests for tools/corpus_audit.py. Every check is run on clean data (it must pass) and on a corpus with exactly one planted
defect (it must fail, and the other checks must stay as they were). The corpora and PGNs are built in a temporary folder."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import corpus_audit as ca  # noqa: E402

SEED = 22
SOURCE = "run-a/match.pgn"
OTHER_SOURCE = "run-b/match.pgn"
RESERVED_SOURCE = "run-r/match.pgn"
FULL = {"pipeline": {"status": "recovered", "new_commit": "c" * 40, "new_jar_sha256": "a" * 64}, "jars": {}}
JAR_ONLY = {"pipeline": {"status": "recovered", "new_commit": None, "new_jar_sha256": None}, "jars": {"base.jar": "b" * 64}}
NOTHING = {"pipeline": {"status": "unrecovered"}, "jars": {}}


def opening_for(split, salt=0):
    """A bare kings and pawn opening FEN whose group lands in the given split, so a test row can be consistent."""
    n = 0
    for black_pawn in "abcdefgh":
        for white_pawn in "abcdefgh":
            fen = f"4k3/{_rank(black_pawn, 'p')}/8/8/8/8/{_rank(white_pawn, 'P')}/4K3 w - - 0 1"
            if ca.split_of(" ".join(fen.split()[:4]), SEED) == split:
                if n == salt:
                    return fen
                n += 1
    raise AssertionError("no opening found")


def _rank(file_letter, piece):
    i = "abcdefgh".index(file_letter)
    return (str(i) if i else "") + piece + (str(7 - i) if i < 7 else "")


def fen4(fen):
    return " ".join(fen.split()[:4])


def row(key, split, uids, results=("1-0",), natural=None, identity=FULL, fen6=None):
    wins, draws, losses = (results.count(x) for x in ("1-0", "1/2-1/2", "0-1"))
    total = len(results)
    natural = total if natural is None else natural
    return {"fen4": key, "representative_fen6": fen6 or key + " 3 12", "total": total, "wins": wins, "draws": draws,
            "losses": losses, "empirical_mean_outcome": (wins + 0.5 * draws) / total, "natural_count": natural,
            "adjudicated_count": total - natural, "has_conflicting_outcomes": len({*results}) > 1,
            "game_uids": uids, "splits": [split], "source_engine_revisions": {SOURCE: copy.deepcopy(identity)}}


def epd_line(r):
    if r["has_conflicting_outcomes"]:
        return f"{r['fen4']} [{r['empirical_mean_outcome']:.6f}]"
    word = "1-0" if r["wins"] else "0-1" if r["losses"] else "1/2-1/2"
    return f'{r["fen4"]} c9 "{word}";'


def write_corpus(directory, rows, confirmation=("kk w - -",), epd_lines=None):
    directory.mkdir(parents=True, exist_ok=True)
    for s in ca.SPLITS:
        lines = epd_lines[s] if epd_lines and s in epd_lines else [epd_line(r) for r in rows[s]]
        (directory / f"{s}.epd").write_text("\n".join(lines) + "\n", encoding="ascii")
        (directory / f"{s}.provenance.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows[s]), encoding="ascii")
    conf = confirmation if isinstance(confirmation, (list, tuple)) else []
    (directory / "confirmation.epd").write_text("".join(f'{k} c9 "1-0";\n' for k in conf), encoding="ascii")
    (directory / "manifest.json").write_text(json.dumps({"seed": SEED, "reservation_sha256": None, "training_inputs": [
        {"id": "a", "sha256": "1" * 64}]}), encoding="ascii")


K1 = "4k3/8/8/8/8/8/4P3/4K3 w - -"
K2 = "4k3/8/8/8/8/8/3P4/4K3 w - -"
K3 = "4k3/8/8/8/8/8/2P5/4K3 w - -"
K4 = "4k3/8/8/8/8/8/1P6/4K3 w - -"
K5 = "4k3/8/8/8/8/8/P7/4K3 w - -"
K6 = "4k3/8/8/8/8/8/5P2/4K3 w - -"


def clean_rows():
    return {
        "train": [row(K1, "train", [f"{SOURCE}#game-1"]), row(K2, "train", [f"{SOURCE}#game-1"], ("1/2-1/2",))],
        "validation": [row(K3, "validation", [f"{SOURCE}#game-2"], ("0-1",))],
        "test": [row(K4, "test", [f"{SOURCE}#game-3"], ("1-0",))],
    }


RUNS = {"runs": [{"id": "a", "path": SOURCE, "role": "train"}, {"id": "r", "path": RESERVED_SOURCE, "role": "confirm"}]}
RESERVATION = {"reserved_before_training_data_construction": [{"id": "r", "sha256": "9" * 64, "games": 1}]}


class CorpusTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        (self.tmp / "runs.json").write_text(json.dumps(RUNS), encoding="ascii")
        (self.tmp / "reservation.json").write_text(json.dumps(RESERVATION), encoding="ascii")

    def run_audit(self, rows=None, **kw):
        write_corpus(self.tmp / "c", rows or clean_rows(), **{k: v for k, v in kw.items() if k in ("confirmation", "epd_lines")})
        return ca.audit(self.tmp / "c", runs=self.tmp / "runs.json", reservation=self.tmp / "reservation.json",
                        **{k: v for k, v in kw.items() if k not in ("confirmation", "epd_lines")})

    def assertOnlyFails(self, report, *ids):
        failed = [k for k, v in report["checks"].items() if k != "games" and v.get("status") == "fail"]
        self.assertEqual(sorted(ids), sorted(failed), report["checks"])


class CleanAndStructure(CorpusTestCase):
    def test_clean_corpus_passes(self):
        r = self.run_audit()
        self.assertEqual("PASS", r["verdict"], r["failed_checks"])
        self.assertEqual({"train": 2, "validation": 1, "test": 1}, r["rows"])

    def test_report_names_inputs_by_relative_name_only(self):
        text = json.dumps(self.run_audit())
        self.assertNotIn(str(self.tmp), text)
        self.assertIn("train.provenance.jsonl", text)

    def test_row_count_mismatch_fails_structure(self):
        lines = {"train": [epd_line(r) for r in clean_rows()["train"]][:1]}
        self.assertOnlyFails(self.run_audit(epd_lines=lines), "F1")

    def test_epd_and_provenance_keys_must_agree(self):
        lines = {"train": [epd_line(r) for r in clean_rows()["train"]]}
        lines["train"][0] = lines["train"][0].replace(K1, K5)
        self.assertOnlyFails(self.run_audit(epd_lines=lines), "F1")

    def test_counts_that_do_not_add_up_fail_labels(self):
        rows = clean_rows()
        rows["train"][0]["wins"] = 2
        self.assertOnlyFails(self.run_audit(rows), "F2")

    def test_epd_result_that_contradicts_the_counts_fails_labels(self):
        lines = {"train": [epd_line(r) for r in clean_rows()["train"]]}
        lines["train"][0] = lines["train"][0].replace("1-0", "0-1")
        self.assertOnlyFails(self.run_audit(epd_lines=lines), "F2")

    def test_conflicting_outcome_row_carries_its_mean(self):
        rows = clean_rows()
        rows["train"][0] = row(K1, "train", [f"{SOURCE}#game-1", f"{SOURCE}#game-4"], ("1-0", "0-1"))
        r = self.run_audit(rows)
        self.assertEqual("PASS", r["verdict"])
        lines = {"train": [epd_line(x) for x in rows["train"]]}
        lines["train"][0] = f"{K1} [0.900000]"
        self.assertOnlyFails(self.run_audit(rows, epd_lines=lines), "F2")

    def test_a_mean_rounded_to_six_decimals_is_accepted_and_a_wrong_one_is_not(self):
        rows = clean_rows()
        games = [f"{SOURCE}#game-{i}" for i in (1, 4, 5)]
        rows["train"][0] = row(K1, "train", games, ("1/2-1/2", "1/2-1/2", "0-1"))
        rows["train"][0]["empirical_mean_outcome"] = 0.333333
        lines = {"train": [epd_line(rows["train"][0]), epd_line(rows["train"][1])]}
        self.assertEqual("PASS", self.run_audit(rows, epd_lines=lines)["verdict"])
        rows["train"][0]["empirical_mean_outcome"] = 0.34
        self.assertOnlyFails(self.run_audit(rows, epd_lines=lines), "F2")

    def test_observations_must_match_the_listed_games(self):
        rows = clean_rows()
        rows["train"][0]["game_uids"] = []
        self.assertOnlyFails(self.run_audit(rows), "F2")

    def test_repeated_position_inside_a_split_fails(self):
        rows = clean_rows()
        rows["train"].append(copy.deepcopy(rows["train"][0]))
        rows["train"][-1]["game_uids"] = [f"{SOURCE}#game-9"]
        self.assertOnlyFails(self.run_audit(rows), "F3")


class Leakage(CorpusTestCase):
    def test_exact_position_in_two_splits_fails_exact_and_mirror_checks(self):
        rows = clean_rows()
        rows["validation"].append(row(K1, "validation", [f"{SOURCE}#game-5"]))
        self.assertOnlyFails(self.run_audit(rows), "L1", "L2")

    def test_mirror_image_in_another_split_fails_only_the_mirror_check(self):
        rows = clean_rows()
        rows["validation"].append(row(ca.mirror_fen4(K1), "validation", [f"{SOURCE}#game-5"]))
        self.assertOnlyFails(self.run_audit(rows), "L2")

    def test_a_game_in_two_splits_fails(self):
        rows = clean_rows()
        rows["test"][0]["game_uids"] = [f"{SOURCE}#game-1"]
        self.assertOnlyFails(self.run_audit(rows), "L3")

    def test_row_split_field_must_match_its_file(self):
        rows = clean_rows()
        rows["test"][0]["splits"] = ["validation"]
        self.assertOnlyFails(self.run_audit(rows), "L3")

    def test_confirmation_position_in_training_fails_exact_and_mirror(self):
        r = self.run_audit(confirmation=[K1])
        self.assertOnlyFails(r, "L4")
        self.assertEqual(1, r["checks"]["L4"]["exact_in_training"])

    def test_confirmation_mirror_of_a_training_position_fails(self):
        r = self.run_audit(confirmation=[ca.mirror_fen4(K2)])
        self.assertOnlyFails(r, "L4")
        self.assertEqual(0, r["checks"]["L4"]["exact_in_training"])
        self.assertEqual(1, r["checks"]["L4"]["exact_or_mirrored_in_training"])

    def test_clean_confirmation_passes_and_reports_keys_only(self):
        r = self.run_audit(confirmation=[K5, K6])
        self.assertEqual("pass", r["checks"]["L4"]["status"])
        self.assertEqual("position keys only, no labels", r["checks"]["L4"]["read"])
        self.assertNotIn("confirmation.provenance.jsonl", r["inputs_sha256"])

    def test_confirmation_labels_are_parsed_for_format_and_dropped(self):
        p = self.tmp / "c.epd"
        p.write_text(f'{K1} c9 "1-0";\n{K2} [0.250000]\n', encoding="ascii")
        self.assertEqual([(K1, None), (K2, None)], ca.read_epd(p, keep_labels=False))

    def test_training_row_citing_a_reserved_archive_fails(self):
        rows = clean_rows()
        rows["train"][0]["game_uids"] = [f"{RESERVED_SOURCE}#game-1"]
        self.assertOnlyFails(self.run_audit(rows), "L5")

    def test_training_row_citing_an_unlisted_archive_fails(self):
        rows = clean_rows()
        rows["train"][0]["game_uids"] = [f"{OTHER_SOURCE}#game-1"]
        self.assertOnlyFails(self.run_audit(rows), "L5")


class Identity(CorpusTestCase):
    def test_unrecovered_engine_identity_is_listed_as_a_finding_and_jar_only_passes(self):
        rows = clean_rows()
        for split_rows in rows.values():
            for r_ in split_rows:
                r_["source_engine_revisions"][SOURCE] = copy.deepcopy(NOTHING)
        r = self.run_audit(rows)
        self.assertEqual("PASS", r["verdict"])
        self.assertIn("E1", r["findings"])
        self.assertEqual([SOURCE], r["checks"]["E1"]["sources_with_unrecovered_identity"])
        self.assertEqual([], self.run_audit()["findings"])

    def test_rows_of_one_source_with_different_identity_fail(self):
        rows = clean_rows()
        rows["train"][0] = row(K1, "train", [f"{SOURCE}#game-1"], identity=NOTHING)
        self.assertOnlyFails(self.run_audit(rows), "E1")

    def test_identity_classes(self):
        self.assertEqual("full", ca.identity_class(FULL))
        self.assertEqual("jar_only", ca.identity_class(JAR_ONLY))
        self.assertEqual("commit_only", ca.identity_class({"pipeline": {"candidate_commit": "x"}, "jars": {}}))
        self.assertEqual("unrecovered", ca.identity_class(NOTHING))


class Malformed(CorpusTestCase):
    def test_missing_file_is_an_input_error(self):
        write_corpus(self.tmp / "c", clean_rows())
        (self.tmp / "c" / "validation.epd").unlink()
        with self.assertRaises(ca.CorpusFormatError):
            ca.audit(self.tmp / "c")

    def test_bad_json_names_file_and_line(self):
        write_corpus(self.tmp / "c", clean_rows())
        with open(self.tmp / "c" / "test.provenance.jsonl", "a", encoding="ascii") as fh:
            fh.write("{not json\n")
        with self.assertRaisesRegex(ca.CorpusFormatError, r"test.provenance.jsonl:2"):
            ca.audit(self.tmp / "c")

    def test_bad_epd_line_names_file_and_line(self):
        lines = {"train": [epd_line(clean_rows()["train"][0]), "garbage"]}
        with self.assertRaisesRegex(ca.CorpusFormatError, r"train.epd:2"):
            self.run_audit(epd_lines=lines)

    def test_provenance_row_without_a_field_is_an_input_error(self):
        rows = clean_rows()
        lines = {"train": [epd_line(r) for r in rows["train"]]}
        del rows["train"][0]["wins"]
        with self.assertRaisesRegex(ca.CorpusFormatError, r"train.provenance.jsonl:1"):
            self.run_audit(rows, epd_lines=lines)

    def test_main_exit_codes(self):
        write_corpus(self.tmp / "c", clean_rows())
        self.assertEqual(0, ca.main(["--corpus", str(self.tmp / "c"), "--out", str(self.tmp / "o.json")]))
        self.assertEqual("PASS", json.loads((self.tmp / "o.json").read_text())["verdict"])
        rows = clean_rows()
        rows["validation"].append(row(K1, "validation", [f"{SOURCE}#game-5"]))
        write_corpus(self.tmp / "d", rows)
        self.assertEqual(1, ca.main(["--corpus", str(self.tmp / "d")]))
        self.assertEqual(2, ca.main(["--corpus", str(self.tmp / "nowhere")]))


class Keys(unittest.TestCase):
    def test_mirror_is_an_involution_and_maps_castling_and_ep(self):
        for f in ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3", "4k3/8/8/8/8/8/4P3/4K3 w - -",
                  "r3k2r/8/8/pP6/8/8/8/R3K2R w Kq a6"):
            self.assertEqual(f, ca.mirror_fen4(ca.mirror_fen4(f)))
        self.assertEqual("r3k2r/8/8/8/Pp6/8/8/R3K2R b Qk a3", ca.mirror_fen4("r3k2r/8/8/pP6/8/8/8/R3K2R w Kq a6"))
        self.assertEqual("4k3/4p3/8/8/8/8/8/4K3 b - -", ca.mirror_fen4(K1))
        self.assertEqual("rnbqkbnr/pppp1ppp/8/4p3/8/8/PPPPPPPP/RNBQKBNR w KQkq e6", ca.mirror_fen4(
            "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3"))
        self.assertEqual(ca.canonical_key(K1), ca.canonical_key(ca.mirror_fen4(K1)))

    def test_ep_square_is_dropped_only_when_no_pawn_can_capture(self):
        no_capture = "1B4k1/4b1pp/1p6/p7/r3p3/6P1/1P3P1P/4R1K1 w - a6"      # a row of the real corpus, no white pawn on b5
        capture = "4k3/8/8/pP6/8/8/8/4K3 w - a6"
        black = "4k3/8/8/8/1pP5/8/8/4K3 b - c3"
        self.assertFalse(ca.ep_capturable(no_capture))
        self.assertEqual("1B4k1/4b1pp/1p6/p7/r3p3/6P1/1P3P1P/4R1K1 w - -", ca.normalise_ep(no_capture))
        self.assertTrue(ca.ep_capturable(capture))
        self.assertEqual(capture, ca.normalise_ep(capture))
        self.assertTrue(ca.ep_capturable(black))
        self.assertTrue(ca.ep_capturable(K1))

    def test_split_of_is_deterministic_and_close_to_80_10_10(self):
        counts = {"train": 0, "validation": 0, "test": 0}
        for i in range(4000):
            counts[ca.split_of(f"opening-{i}", SEED)] += 1
        self.assertEqual(ca.split_of("opening-1", SEED), ca.split_of("opening-1", SEED))
        self.assertAlmostEqual(0.8, counts["train"] / 4000, delta=0.03)
        self.assertAlmostEqual(0.1, counts["validation"] / 4000, delta=0.02)
        self.assertNotEqual([ca.split_of(f"o{i}", 1) for i in range(50)], [ca.split_of(f"o{i}", 2) for i in range(50)])

    def test_uncapturable_ep_cross_split_duplicate_is_a_leak_under_the_corrected_key(self):
        plain = "4k3/8/8/8/8/8/4P3/4K3 w - -"
        pushed = "4k3/8/8/8/8/8/4P3/4K3 w - e6"
        rows = clean_rows()
        rows["train"][0] = row(plain, "train", [f"{SOURCE}#game-1"])
        rows["validation"][0] = row(pushed, "validation", [f"{SOURCE}#game-2"], ("0-1",))
        with tempfile.TemporaryDirectory() as t:
            write_corpus(Path(t) / "c", rows)
            r = ca.audit(Path(t) / "c")
        self.assertEqual("fail", r["checks"]["L1"]["status"])     # the same position, whatever the unusable square says
        self.assertEqual("finding", r["checks"]["K1"]["status"])
        self.assertEqual(1, r["checks"]["K1"]["cross_split_overlap_after_dropping_uncapturable_ep_up_to_mirror"]["train&validation"])


# ---------------------------------------------------------------------------------------------------------------
# PGN, log and the adjudication replay
# ---------------------------------------------------------------------------------------------------------------

def game_text(result, termination, scores, sans=None, fen=None, plycount=None, white="NEW", black="OLD", forced=()):
    sans = sans or [("Nf3", "Nc6", "Ng1", "Nb8")[i % 4] for i in range(len(scores))]
    heads = [("Event", "?"), ("White", white), ("Black", black), ("Result", result),
             ("FEN", fen or opening_for("train")), ("PlyCount", str(len(scores) if plycount is None else plycount))]
    if termination:
        heads.append(("Termination", termination))
    out = "".join(f'[{k} "{v}"]\n' for k, v in heads) + "\n"
    toks = []
    for i, (s, san) in enumerate(zip(scores, sans)):
        num = f"{i // 2 + 1}. " if i % 2 == 0 else ""
        comment = "" if i in forced or s is None else f" {{{s / 100:+.2f}/10 0.1s}}"
        toks.append(f"{num}{san}{comment}")
    return out + " ".join(toks) + f" {result}\n\n"


def log_text(entries):
    return "".join(f"Finished game {i} ({w} vs {b}): {r} {{{reason}}}\n" for i, (w, b, r, reason) in enumerate(entries, 1))


RESIGN = (5, 400)
DRAW = (2, 2, 10)


def white_loses(n_bad=5, extra=0, forced=()):
    """White moves on the odd plies. n_bad consecutive white scores of -500, black plays +500 in reply."""
    scores = []
    for i in range(2 * n_bad - 1 + extra):
        scores.append(-500 if i % 2 == 0 else 500)
    return scores


class AdjudicationReplay(unittest.TestCase):
    def parse(self, text):
        p = Path(tempfile.mkdtemp()) / "m.pgn"
        p.write_text(text, encoding="utf-8")
        return ca.parse_pgn(p)[0]

    def test_resign_fires_on_the_fifth_losing_move_of_one_side(self):
        g = self.parse(game_text("0-1", "adjudication", white_loses()))
        self.assertEqual((9, "0-1"), ca.replay_adjudicator(g, RESIGN, None))

    def test_a_forced_move_resets_the_count(self):
        g = self.parse(game_text("0-1", "adjudication", white_loses(), forced=(4,)))
        self.assertIsNone(ca.replay_adjudicator(g, RESIGN, None))

    def test_an_interrupting_score_resets_the_count(self):
        scores = white_loses()
        scores[4] = -100
        g = self.parse(game_text("0-1", "adjudication", scores))
        self.assertIsNone(ca.replay_adjudicator(g, RESIGN, None))

    def test_black_losing_gives_white_the_win(self):
        scores = [500 if i % 2 == 0 else -500 for i in range(10)]
        g = self.parse(game_text("1-0", "adjudication", scores))
        self.assertEqual((10, "1-0"), ca.replay_adjudicator(g, RESIGN, None))

    def test_draw_needs_the_move_number_and_consecutive_quiet_plies(self):
        quiet = [0] * 8
        g = self.parse(game_text("1/2-1/2", "adjudication", quiet))
        self.assertEqual((4, "1/2-1/2"), ca.replay_adjudicator(g, None, DRAW))
        self.assertEqual((8, "1/2-1/2"), ca.replay_adjudicator(g, None, (4, 2, 10)))   # move 4 is only reached at ply 8
        self.assertIsNone(ca.replay_adjudicator(self.parse(game_text("1/2-1/2", "adjudication", [0, 50] * 4)), None, DRAW))

    def test_a_pawn_move_or_capture_resets_the_draw_count(self):
        sans = ["Nf3", "Nc6", "e4", "Nb8", "Ng1", "Nc6", "Nf3", "Nb8"]
        g = self.parse(game_text("1/2-1/2", "adjudication", [0] * 8, sans=sans))
        self.assertEqual((6, "1/2-1/2"), ca.replay_adjudicator(g, None, DRAW))
        captures = ["Nf3", "Nc6", "Nxe5", "Nb8", "Ng1", "Nc6", "Nf3", "Nb8"]
        self.assertEqual((6, "1/2-1/2"), ca.replay_adjudicator(
            self.parse(game_text("1/2-1/2", "adjudication", [0] * 8, sans=captures)), None, DRAW))

    def test_the_last_ply_of_a_natural_game_is_not_offered_to_the_rule(self):
        g = self.parse(game_text("0-1", None, white_loses()))
        self.assertIsNone(ca.replay_adjudicator(g, RESIGN, None))
        g2 = self.parse(game_text("0-1", None, white_loses(extra=2)))
        self.assertEqual((9, "0-1"), ca.replay_adjudicator(g2, RESIGN, None))

    def test_comment_parsing(self):
        self.assertEqual((1, 4), ca.parse_comment("{+0.01/4 0.16s}"))
        self.assertEqual((0, 8), ca.parse_comment("{0.00/8 0.18s}"))
        self.assertEqual((-1234, 20), ca.parse_comment("{-12.34/20 1.2s}"))
        self.assertEqual((10000, 5), ca.parse_comment("{+M3/5 0.1s}"))
        self.assertEqual((-10000, 5), ca.parse_comment("{-M3/5 0.1s}"))
        self.assertEqual((None, 0), ca.parse_comment("{book}"))


class GameRecord(CorpusTestCase):
    def build(self, games, log_entries, rows, **audit_kw):
        run = self.tmp / "run"
        run.mkdir(exist_ok=True)
        (run / "match.pgn").write_text("".join(games), encoding="utf-8")
        (run / "match.log").write_text(log_text(log_entries), encoding="utf-8")
        write_corpus(self.tmp / "c", rows)
        return ca.audit(self.tmp / "c", pgns={SOURCE: run / "match.pgn"}, resign=RESIGN, draw=DRAW, **audit_kw)

    def consistent(self):
        """Three games, one per split, openings chosen so the split rule agrees, results from the game record."""
        openings = {s: opening_for(s) for s in ca.SPLITS}
        g1 = game_text("0-1", "adjudication", white_loses(), fen=openings["train"])
        g2 = game_text("1/2-1/2", "adjudication", [0] * 4, fen=openings["validation"])
        g3 = game_text("1-0", None, [30, -20, 35, -25, 40], fen=openings["test"])
        log = [("NEW", "OLD", "0-1", "Black wins by adjudication"), ("NEW", "OLD", "1/2-1/2", "Draw by adjudication"),
               ("NEW", "OLD", "1-0", "White mates")]
        rows = {
            "train": [row(K1, "train", [f"{SOURCE}#game-1"], ("0-1",), natural=0, fen6=K1 + " 3 3")],
            "validation": [row(K3, "validation", [f"{SOURCE}#game-2"], ("1/2-1/2",), natural=0, fen6=K3 + " 3 2")],
            "test": [row(K4, "test", [f"{SOURCE}#game-3"], ("1-0",), natural=1, fen6=K4 + " 1 2")],
        }
        return [g1, g2, g3], log, rows

    def games_report(self, r):
        return r["checks"]["games"][SOURCE]

    def cross_archive(self, row_kw, drop=None):
        """G6 on two one-game archives, with one train row that cites game 1 of each. `drop` leaves one archive out."""
        g1 = game_text("0-1", "adjudication", white_loses(), fen=opening_for("train"))
        g2 = game_text("1-0", None, [30, -20, 35, -25, 40], fen=opening_for("train"))
        games = {}
        for name, text in (("a", g1), ("b", g2)):
            (self.tmp / f"{name}.pgn").write_text(text, encoding="utf-8")
            games[f"{name}.pgn"] = ca.parse_pgn(self.tmp / f"{name}.pgn")
        rows = {"train": [row(K1, "train", ["a.pgn#game-1", "b.pgn#game-1"], fen6=K1 + " 3 3", **row_kw)],
                "validation": [], "test": []}
        write_corpus(self.tmp / "c", rows)
        parsed = {s: ca.read_provenance(self.tmp / "c" / f"{s}.provenance.jsonl") for s in ca.SPLITS}
        games.pop(drop, None)
        return ca.check_cross_archive_rows(games, parsed, SEED)

    def test_an_unresolved_cross_archive_row_is_a_finding_and_a_missing_g6_says_not_run(self):
        r = self.cross_archive({"results": ("0-1", "1-0"), "natural": 1}, drop="b.pgn")
        self.assertEqual("finding", r["status"])
        self.assertEqual((1, 0, 1), (r["rows_citing_more_than_one_archive"], r["rows_verified"], r["rows_unresolved_no_pgn"]))
        full = self.build(*self.consistent())            # one PGN only: G6 cannot run, and the report says so
        self.assertEqual("not run", full["checks"]["G6"]["status"])
        self.assertEqual("PASS", full["verdict"])
        two = ca.g6_not_run({"train": [ca.Row(row(K1, "train", ["a.pgn#game-1", "b.pgn#game-1"]), "x")],
                             "validation": [], "test": []}, 1)
        self.assertEqual(1, two["rows_citing_more_than_one_archive"])

    def test_a_row_citing_games_of_two_archives_is_verified_against_both(self):
        ok = self.cross_archive({"results": ("0-1", "1-0"), "natural": 1})
        self.assertEqual("pass", ok["status"])
        self.assertEqual((1, 1, 0), (ok["rows_citing_more_than_one_archive"], ok["rows_verified"], ok["rows_unresolved_no_pgn"]))
        bad = self.cross_archive({"results": ("0-1", "0-1"), "natural": 1})
        self.assertEqual("fail", bad["status"])
        self.assertIn("row_result_counts_differ_from_the_game_record", bad["violations"])

    def test_consistent_record_passes_every_game_check(self):
        r = self.build(*self.consistent())
        self.assertEqual("PASS", r["verdict"], r["failed_checks"])
        g = self.games_report(r)
        self.assertEqual({"adjudication": 2, "natural": 1}, g["G1"]["classes"])
        self.assertEqual(3, g["G2_G3"]["rows_verified_against_the_game_record"])

    def test_row_result_that_differs_from_the_game_fails(self):
        games, log, rows = self.consistent()
        rows["train"][0] = row(K1, "train", [f"{SOURCE}#game-1"], ("1-0",), natural=0, fen6=K1 + " 3 3")
        r = self.build(games, log, rows)
        self.assertEqual([f"{SOURCE}:G2_G3"], r["failed_checks"])

    def test_row_termination_class_that_differs_from_the_game_fails(self):
        games, log, rows = self.consistent()
        rows["train"][0] = row(K1, "train", [f"{SOURCE}#game-1"], ("0-1",), natural=1, fen6=K1 + " 3 3")
        self.assertEqual([f"{SOURCE}:G2_G3"], self.build(games, log, rows)["failed_checks"])

    def test_row_in_the_wrong_split_for_its_opening_fails(self):
        games, log, rows = self.consistent()
        wrong = {"train": rows["train"], "validation": rows["test"], "test": rows["validation"]}
        for s, rs in wrong.items():
            for rr in rs:
                rr["splits"] = [s]
        r = self.build(games, log, wrong)
        self.assertIn(f"{SOURCE}:G2_G3", r["failed_checks"])
        self.assertIn("opening_group_is_in_another_split", self.games_report(r)["G2_G3"]["violations"])

    def test_position_later_than_the_game_ends_fails(self):
        games, log, rows = self.consistent()
        rows["train"][0]["representative_fen6"] = K1 + " 3 90"
        self.assertEqual([f"{SOURCE}:G2_G3"], self.build(games, log, rows)["failed_checks"])

    def test_row_citing_a_game_outside_the_pgn_fails(self):
        games, log, rows = self.consistent()
        rows["train"][0]["game_uids"] = [f"{SOURCE}#game-40"]
        self.assertEqual([f"{SOURCE}:G2_G3"], self.build(games, log, rows)["failed_checks"])

    def test_log_that_disagrees_with_the_pgn_fails_pairing(self):
        games, log, rows = self.consistent()
        log[0] = ("NEW", "OLD", "1-0", "White wins by adjudication")
        r = self.build(games, log, rows)
        self.assertEqual([f"{SOURCE}:G1"], r["failed_checks"])

    def test_log_reason_that_disagrees_with_the_termination_tag_fails(self):
        games, log, rows = self.consistent()
        log[2] = ("NEW", "OLD", "1-0", "White wins by adjudication")
        self.assertIn(f"{SOURCE}:G1", self.build(games, log, rows)["failed_checks"])

    def test_plycount_tag_that_differs_from_the_moves_fails(self):
        games, log, rows = self.consistent()
        games[2] = game_text("1-0", None, [30, -20, 35, -25, 40], fen=opening_for("test"), plycount=7)
        self.assertEqual([f"{SOURCE}:G1"], self.build(games, log, rows)["failed_checks"])

    def test_adjudicated_game_the_rule_would_not_end_fails_replay(self):
        games, log, rows = self.consistent()
        games[0] = game_text("0-1", "adjudication", white_loses(n_bad=4), fen=opening_for("train"))
        r = self.build(games, log, rows)
        self.assertEqual([f"{SOURCE}:G4"], r["failed_checks"])
        self.assertIn("adjudicated_game_the_rule_would_not_end", self.games_report(r)["G4"]["violations"])

    def test_adjudication_that_gives_the_other_result_fails_replay(self):
        games, log, rows = self.consistent()
        games[0] = game_text("1-0", "adjudication", white_loses(), fen=opening_for("train"))
        log[0] = ("NEW", "OLD", "1-0", "White wins by adjudication")
        rows["train"][0] = row(K1, "train", [f"{SOURCE}#game-1"], ("1-0",), natural=0, fen6=K1 + " 3 3")
        r = self.build(games, log, rows)
        self.assertEqual([f"{SOURCE}:G4"], r["failed_checks"])

    def test_natural_game_that_the_rule_would_have_ended_fails_replay(self):
        games, log, rows = self.consistent()
        games[2] = game_text("1-0", None, [-500, 500] * 7, fen=opening_for("test"))
        r = self.build(games, log, rows)
        self.assertEqual([f"{SOURCE}:G4"], r["failed_checks"])

    def test_duplicate_games_are_counted_and_a_row_citing_the_later_copy_is_flagged(self):
        games, log, rows = self.consistent()
        games.append(games[0])
        log.append(log[0])
        rows["train"][0] = row(K1, "train", [f"{SOURCE}#game-1", f"{SOURCE}#game-4"], ("0-1", "0-1"), natural=0,
                               fen6=K1 + " 3 3")
        r = self.build(games, log, rows)
        g = self.games_report(r)
        self.assertEqual(1, g["G5"]["extra_copies"])
        self.assertEqual(1, g["G2_G3"]["rows_citing_a_later_copy_of_a_duplicate_game"])

    def test_the_pgn_must_be_the_archive_the_manifest_recorded(self):
        games, log, rows = self.consistent()
        r = self.build(games, log, rows, runs=self.tmp / "runs.json")
        self.assertEqual([f"{SOURCE}:G0"], r["failed_checks"])           # the fixture manifest records a placeholder hash
        manifest = json.loads((self.tmp / "c" / "manifest.json").read_text())
        manifest["training_inputs"][0]["sha256"] = ca.sha256_file(self.tmp / "run" / "match.pgn")
        (self.tmp / "c" / "manifest.json").write_text(json.dumps(manifest), encoding="ascii")
        r = ca.audit(self.tmp / "c", pgns={SOURCE: self.tmp / "run" / "match.pgn"}, runs=self.tmp / "runs.json", resign=RESIGN, draw=DRAW)
        self.assertEqual("PASS", r["verdict"], r["failed_checks"])
        self.assertEqual("skipped", self.games_report(self.build(games, log, rows))["G0"]["status"])

    def test_missing_pgn_is_an_input_error(self):
        write_corpus(self.tmp / "c", clean_rows())
        with self.assertRaises(ca.CorpusFormatError):
            ca.audit(self.tmp / "c", pgns={SOURCE: self.tmp / "nothing.pgn"})

    def test_adjudication_settings_are_read_from_a_run_manifest(self):
        p = self.tmp / "argument-manifest.json"
        p.write_text(json.dumps({"Arguments": ["-resign", "movecount=5", "score=400", "-draw", "movenumber=40", "movecount=8",
                                               "score=10", "-sprt", "elo0=-5"]}), encoding="ascii")
        self.assertEqual({"resign": (5, 400), "draw": (40, 8, 10)}, ca.adjudication_from_manifest(p))


if __name__ == "__main__":
    unittest.main()
