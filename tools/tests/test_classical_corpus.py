"""Leakage controls and reservation rules of the Classical corpus builder (tools/classical_corpus.py)."""
import argparse
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import classical_corpus as cc  # noqa: E402
from pgn_pipeline.archive import ReplayedGame, ReplayedPly  # noqa: E402

LOOSE = dict(skip_open_plies=0, min_quiet_plies=1, min_ply_gap=1)


def pawn_position(square: int, white_to_move: bool = True) -> str:
    """A distinct king-and-pawn position per square index 0..47 (rank 2 up to rank 7)."""
    rank, file = divmod(square, 8)
    rows = ["8"] * 8
    rows[0] = "4k3"
    rows[7] = "4K3"
    rows[6 - rank] = "".join(["1" if i != file else "P" for i in range(8)]).replace("1111111", "7")
    board = "/".join(rows)
    return f"{board} {'w' if white_to_move else 'b'} - -"


def ply(n: int, fen_after: str) -> ReplayedPly:
    return ReplayedPly(n, "x", "e2e3", fen_after, fen_after, False, False, 3, 0, 0, (), "cp", 0, 1, 0.1, "")


def game(source: str, index: int, opening: str, result: str, fens, termination="natural", fingerprint=None,
         duplicate_of=None, quarantined=False) -> ReplayedGame:
    plies = tuple(ply(i + 1, f) for i, f in enumerate(fens))
    return ReplayedGame(source, "0" * 64, index, "NEW", "OLD", result, termination, termination, opening, {},
                        "cutechess", "white", quarantined, (), fingerprint or f"{source}-{index}", duplicate_of, plies)


def openings_in_different_splits(seed: int):
    """Two opening FENs that the split assigns to different splits."""
    first = pawn_position(0) + " 0 1"
    for i in range(1, 48):
        other = pawn_position(i) + " 0 1"
        if cc.split_of(cc.fen4_of(other), seed) != cc.split_of(cc.fen4_of(first), seed):
            return first, other
    raise AssertionError("no pair of openings in different splits")


class MirrorTest(unittest.TestCase):
    def test_start_position_mirrors_to_itself_with_the_other_side_to_move(self):
        start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
        self.assertEqual("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq -", cc.mirror_fen4(start))

    def test_mirror_is_an_involution_and_flips_en_passant_and_castling(self):
        fen4 = "r3k2r/8/8/3pP3/8/8/8/R3K2R w Kq d6"
        mirrored = cc.mirror_fen4(fen4)
        self.assertEqual("r3k2r/8/8/8/3Pp3/8/8/R3K2R b Qk d3", mirrored)
        self.assertEqual(fen4, cc.mirror_fen4(mirrored))

    def test_canonical_key_is_shared_by_a_position_and_its_mirror(self):
        fen4 = pawn_position(10)
        self.assertEqual(cc.canonical_key(fen4), cc.canonical_key(cc.mirror_fen4(fen4)))


class SplitTest(unittest.TestCase):
    def test_split_is_deterministic_and_close_to_80_10_10(self):
        counts = {"train": 0, "validation": 0, "test": 0}
        for i in range(3000):
            name = cc.split_of(f"opening-{i}", 22)
            self.assertEqual(name, cc.split_of(f"opening-{i}", 22))
            counts[name] += 1
        self.assertAlmostEqual(0.8, counts["train"] / 3000, delta=0.04)
        self.assertAlmostEqual(0.1, counts["validation"] / 3000, delta=0.03)

    def test_every_game_from_one_opening_lands_in_one_split(self):
        opening = "8/8/8/8/8/8/8/K6k w - - 0 1"
        games = [game("a.pgn", i, opening, "1-0", [pawn_position(i), pawn_position(i + 1)]) for i in range(6)]
        out = cc.partition(games, 22, **LOOSE)
        used = [name for name, rows in out["rows"].items() if rows]
        self.assertEqual(1, len(used))


class LeakageTest(unittest.TestCase):
    def test_a_position_seen_from_openings_in_different_splits_is_dropped_everywhere(self):
        a, b = openings_in_different_splits(22)
        shared = pawn_position(20)
        games = [game("a.pgn", 1, a, "1-0", [shared, pawn_position(21)]),
                 game("a.pgn", 2, b, "0-1", [shared, pawn_position(22)])]
        out = cc.partition(games, 22, **LOOSE)
        emitted = {r["fen4"] for rows in out["rows"].values() for r in rows}
        self.assertNotIn(cc.fen4_of(shared), emitted)
        self.assertEqual(1, out["dropped_cross_split"])
        self.assertIn(cc.fen4_of(pawn_position(21)), emitted)

    def test_a_position_and_its_mirror_in_different_splits_are_both_dropped(self):
        a, b = openings_in_different_splits(22)
        p = pawn_position(30)
        games = [game("a.pgn", 1, a, "1-0", [p]), game("a.pgn", 2, b, "0-1", [cc.mirror_fen4(p) + " 0 1"])]
        out = cc.partition(games, 22, **LOOSE)
        self.assertEqual(2, out["dropped_mirror_cross_split"])
        self.assertEqual(0, sum(len(rows) for rows in out["rows"].values()))

    def test_a_position_and_its_mirror_in_one_split_are_kept(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        p = pawn_position(30)
        games = [game("a.pgn", 1, a, "1-0", [p]), game("a.pgn", 2, a, "0-1", [cc.mirror_fen4(p) + " 0 1"])]
        out = cc.partition(games, 22, **LOOSE)
        self.assertEqual(2, sum(len(rows) for rows in out["rows"].values()))

    def test_an_unusable_en_passant_square_does_not_make_a_second_position(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        plain = pawn_position(30)
        pushed = plain[:-1] + "e6"                      # no black pawn on e5: no capture can use the square
        games = [game("a.pgn", 1, a, "1-0", [plain]), game("a.pgn", 2, a, "0-1", [pushed])]
        out = cc.partition(games, 22, **LOOSE)
        records = [r for rows in out["rows"].values() for r in rows]
        self.assertEqual([plain], [r["fen4"] for r in records])
        self.assertEqual((1, 0, 1), (records[0]["wins"], records[0]["draws"], records[0]["losses"]))
        self.assertTrue(records[0]["has_conflicting_outcomes"])
        self.assertEqual(plain + " 0 1", records[0]["representative_fen6"])    # the stored FEN6 follows the key

    def test_the_two_spellings_of_a_position_in_different_splits_are_one_leak(self):
        a, b = openings_in_different_splits(22)
        plain = pawn_position(30)
        games = [game("a.pgn", 1, a, "1-0", [plain]), game("a.pgn", 2, b, "0-1", [plain[:-1] + "e6"])]
        out = cc.partition(games, 22, **LOOSE)
        self.assertEqual(1, out["dropped_cross_split"])
        self.assertEqual(0, sum(len(rows) for rows in out["rows"].values()))

    def test_a_capturable_square_stays_part_of_the_position(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        live = "4k3/8/8/pP6/8/8/8/4K3 w - a6"
        plain = "4k3/8/8/pP6/8/8/8/4K3 w - -"
        out = cc.partition([game("a.pgn", 1, a, "1-0", [live]), game("a.pgn", 2, a, "1-0", [plain])], 22, **LOOSE)
        self.assertEqual({live, plain}, {r["fen4"] for rows in out["rows"].values() for r in rows})

    def test_confirmation_overlap_uses_the_corrected_key(self):
        plain = pawn_position(30)
        kept, removed = cc.remove_training_overlap([{"fen4": plain[:-1] + "e6"}], {plain})
        self.assertEqual((0, 1), (len(kept), removed))

    def test_duplicate_and_quarantined_games_contribute_nothing(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        games = [game("a.pgn", 1, a, "1-0", [pawn_position(5)], duplicate_of="a.pgn#game-0"),
                 game("a.pgn", 2, a, "1-0", [pawn_position(6)], quarantined=True)]
        out = cc.partition(games, 22, **LOOSE)
        self.assertEqual(0, sum(len(rows) for rows in out["rows"].values()))

    def test_quarantined_sources_are_left_out_by_default_and_kept_only_when_admitted(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        games = [game("a.pgn", 1, a, "1-0", [pawn_position(6)], quarantined=True)]
        left_out = cc.partition(games, 22, **LOOSE)
        kept = cc.partition(games, 22, admitted_quarantine_sources=frozenset({"a.pgn"}), **LOOSE)
        other = cc.partition(games, 22, admitted_quarantine_sources=frozenset({"b.pgn"}), **LOOSE)
        self.assertEqual(0, sum(len(rows) for rows in left_out["rows"].values()))
        self.assertEqual(1, sum(len(rows) for rows in kept["rows"].values()))
        self.assertEqual(0, sum(len(rows) for rows in other["rows"].values()))

    def test_only_interrupted_sources_qualify_for_admission(self):
        def report(relpath, state):
            return types.SimpleNamespace(relpath=relpath, validation_state=state)
        reports = [report("a.pgn", "INTERRUPTED"), report("b.pgn", "INVALID_EVIDENCE"), report("c.pgn", "OVERRUN"),
                   report("d.pgn", "COMPLETE_CAP"), report("e.pgn", "standalone_pgn")]
        self.assertEqual(frozenset({"a.pgn"}), cc.admitted_sources(reports))

    def test_an_admitted_source_contributes_only_decided_games(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        games = [game("a.pgn", 1, a, "1-0", [pawn_position(6)], quarantined=True),
                 game("a.pgn", 2, a, "*", [pawn_position(7)], quarantined=True)]
        out = cc.partition(games, 22, admitted_quarantine_sources=frozenset({"a.pgn"}), **LOOSE)
        emitted = {r["fen4"] for rows in out["rows"].values() for r in rows}
        self.assertEqual({cc.fen4_of(pawn_position(6))}, emitted)

    def test_adjudicated_and_natural_outcomes_are_counted_separately(self):
        a = "8/8/8/8/8/8/8/K6k w - - 0 1"
        games = [game("a.pgn", 1, a, "1-0", [pawn_position(9)], termination="natural"),
                 game("a.pgn", 2, a, "1-0", [pawn_position(9)], termination="adjudication")]
        out = cc.partition(games, 22, **LOOSE)
        record = next(r for rows in out["rows"].values() for r in rows)
        self.assertEqual((1, 1), (record["natural_count"], record["adjudicated_count"]))
        self.assertEqual(2, len(record["game_uids"]))

    def test_confirmation_positions_that_occur_in_training_exactly_or_mirrored_are_removed(self):
        p, q, r = pawn_position(10), pawn_position(11), pawn_position(12)
        confirm = [{"fen4": cc.fen4_of(p)}, {"fen4": cc.fen4_of(q)}, {"fen4": cc.fen4_of(r)}]
        training = {cc.fen4_of(p), cc.mirror_fen4(cc.fen4_of(q))}
        kept, removed = cc.remove_training_overlap(confirm, training)
        self.assertEqual([cc.fen4_of(r)], [x["fen4"] for x in kept])
        self.assertEqual(2, removed)


class ReservationTest(unittest.TestCase):
    def _setup(self, tmp: Path):
        (tmp / "train.pgn").write_text('[Result "1-0"]\n[Result "0-1"]\n', encoding="ascii")
        (tmp / "confirm.pgn").write_text('[Result "1/2-1/2"]\n', encoding="ascii")
        runs = {"runs": [{"id": "t", "root": "r", "path": "train.pgn", "role": "train"},
                         {"id": "c", "root": "r", "path": "confirm.pgn", "role": "confirm"}]}
        (tmp / "runs.json").write_text(json.dumps(runs), encoding="ascii")
        return runs

    def test_reserve_records_hash_and_count_of_confirmation_archives_only(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            self._setup(tmp)
            cc.cmd_reserve(argparse.Namespace(runs=tmp / "runs.json", root=[f"r={tmp}"], out=tmp / "res.json"))
            reserved = json.loads((tmp / "res.json").read_text())["reserved_before_training_data_construction"]
            self.assertEqual(["c"], [r["id"] for r in reserved])
            self.assertEqual(1, reserved[0]["games"])
            self.assertEqual(64, len(reserved[0]["sha256"]))

    def test_build_refuses_a_training_archive_that_is_reserved_by_hash(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            runs = self._setup(tmp)
            (tmp / "train.pgn").write_bytes((tmp / "confirm.pgn").read_bytes())
            cc.cmd_reserve(argparse.Namespace(runs=tmp / "runs.json", root=[f"r={tmp}"], out=tmp / "res.json"))
            args = argparse.Namespace(runs=tmp / "runs.json", root=[f"r={tmp}"], reservation=tmp / "res.json",
                                      out_dir=tmp / "out", seed=22, engine_jar=None, java=None)
            with self.assertRaisesRegex(SystemExit, "reserved confirmation archive"):
                cc.cmd_build(args)
            self.assertFalse((tmp / "out").exists())
            self.assertEqual(2, len(runs["runs"]))

    def test_build_refuses_when_the_confirm_runs_differ_from_the_reservation(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            self._setup(tmp)
            cc.cmd_reserve(argparse.Namespace(runs=tmp / "runs.json", root=[f"r={tmp}"], out=tmp / "res.json"))
            runs = json.loads((tmp / "runs.json").read_text())
            runs["runs"][1]["id"] = "other"
            (tmp / "runs.json").write_text(json.dumps(runs))
            args = argparse.Namespace(runs=tmp / "runs.json", root=[f"r={tmp}"], reservation=tmp / "res.json",
                                      out_dir=tmp / "out", seed=22, engine_jar=None, java=None)
            with self.assertRaisesRegex(SystemExit, "do not match the reservation"):
                cc.cmd_build(args)


class IdentityTest(unittest.TestCase):
    def test_sibling_jars_give_the_engine_identity_of_a_run_folder(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            (tmp / "match.pgn").write_text('[Result "1-0"]\n', encoding="ascii")
            (tmp / "candidate.jar").write_bytes(b"cand")
            (tmp / "base.jar").write_bytes(b"base")
            identity = cc.sibling_engine_identity(tmp / "match.pgn")
            self.assertEqual({"base.jar", "candidate.jar"}, set(identity))
            self.assertNotEqual(identity["base.jar"], identity["candidate.jar"])

    def test_a_launcher_record_gives_a_jar_hash_but_never_a_commit(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            (tmp / "match.pgn").write_text('[Result "1-0"]\n', encoding="ascii")
            record = {"launcher": {"git_commit": "e97f5c4"},
                      "engines": {"new": {"file": "control.jar", "sha256": "ab" * 32},
                                  "old": {"file": "control.jar", "sha256": "ab" * 32}}}
            (tmp / "launcher-provenance.json").write_text(json.dumps(record), encoding="ascii")
            self.assertEqual({"recorded:new:control.jar": "ab" * 32, "recorded:old:control.jar": "ab" * 32},
                             cc.sibling_engine_identity(tmp / "match.pgn"))
            (tmp / "control.jar").write_bytes(b"kept")
            self.assertEqual({"control.jar", "recorded:new:control.jar", "recorded:old:control.jar"},
                             set(cc.sibling_engine_identity(tmp / "match.pgn")))

    def test_two_sides_with_different_jars_of_one_name_do_not_overwrite_each_other(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            (tmp / "match.pgn").write_text('[Result "1-0"]\n', encoding="ascii")
            record = {"engines": {"new": {"file": "x.jar", "sha256": "ab" * 32}, "old": {"file": "x.jar", "sha256": "cd" * 32}}}
            (tmp / "launcher-provenance.json").write_text(json.dumps(record), encoding="ascii")
            jars = cc.sibling_engine_identity(tmp / "match.pgn")
            self.assertEqual({"ab" * 32, "cd" * 32}, set(jars.values()))
            run = {"id": "x", "engine_identity": {"commit": "c", "jar_sha256": "ab" * 32, "sides": ["new", "old"], "evidence": "d"}}
            with self.assertRaisesRegex(SystemExit, "for the old engine"):
                cc.claimed_identity(run, jars)

    def test_a_claimed_identity_is_accepted_only_for_the_jar_the_run_folder_records(self):
        both = {"recorded:new:control.jar": "ab" * 32, "recorded:old:control.jar": "ab" * 32}
        run = {"id": "x", "engine_identity": {"commit": "5334636", "jar_sha256": "ab" * 32, "sides": ["new", "old"],
                                              "evidence": "doc"}}
        accepted = cc.claimed_identity(run, both)
        self.assertEqual(("5334636", "ab" * 32), (accepted["control_commit"], accepted["control_jar_sha256"]))
        with self.assertRaisesRegex(SystemExit, "does not record the claimed jar hash"):
            cc.claimed_identity(run, {**both, "recorded:old:control.jar": "cd" * 32})
        with self.assertRaises(SystemExit):                    # a kept jar in the folder is not the engine side that played
            cc.claimed_identity(run, {"control.jar": "ab" * 32})
        with self.assertRaises(SystemExit):
            cc.claimed_identity(run, {})

    def test_a_recovered_manifest_wins_over_a_claim_and_a_disagreement_stops_the_build(self):
        claim = {"commit": "c1", "jar_sha256": "ab" * 32, "sides": ["new"], "evidence": "doc"}
        run = {"id": "x", "engine_identity": claim}
        recovered = {"status": "recovered", "new_commit": "c1", "new_jar_sha256": "ab" * 32}
        self.assertIs(recovered, cc.resolve_identity(run, recovered, {}))
        with self.assertRaisesRegex(SystemExit, "disagrees"):
            cc.resolve_identity(run, {"status": "recovered", "new_commit": "other"}, {})
        with self.assertRaisesRegex(SystemExit, "disagrees"):
            cc.resolve_identity(run, {"status": "recovered", "new_jar_sha256": "cd" * 32}, {})
        applied = cc.resolve_identity(run, {"status": "not_recorded_in_pgn_dir"}, {"recorded:new:c.jar": "ab" * 32})
        self.assertEqual("recorded_in_runs_json", applied["status"])

    def test_a_provenance_manifest_with_a_utf8_bom_is_still_read(self):
        from pgn_pipeline.archive import recover_engine_revisions
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            (tmp / "match.pgn").write_text('[Result "1-0"]\n', encoding="ascii")
            body = {"launcher": {"git_commit": "abc"}, "engines": {"new": {"sha256": "n"}, "old": {"sha256": "o"}}}
            (tmp / "provenance.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(body).encode("ascii"))
            revisions = recover_engine_revisions(tmp / "match.pgn")
            self.assertEqual("recovered", revisions["status"])
            self.assertEqual("n", revisions["new_jar_sha256"])


if __name__ == "__main__":
    unittest.main()
