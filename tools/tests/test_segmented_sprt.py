"""Tests of tools/segmented_sprt.py. They play no chess: matches come from tools/tests/sim_cutechess.py."""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(TESTS.parent))
import segmented_sprt as seg  # noqa: E402

RANKS = ["P7", "1P6", "2P5", "3P4", "4P3", "5P2", "6P1", "7P", "N7", "1N6", "2N5", "3N4", "4N3", "5N2", "6N1"]
# 200 textually distinct positions. The simulator does not check that they are legal chess.
LINES = [f"4k3/8/8/8/8/{a}/{b}/4K3 w - - 0 1" for a in RANKS for b in RANKS][:200]
BOOK_200 = ("\n".join(LINES) + "\n").encode()
SAME_POSITION_OTHER_COUNTERS = (LINES[0][:-3] + "7 9\n").encode()
SIM_MODEL = json.dumps({"production": {}, "optimum": {}, "radius": {}, "weight": {}, "scale": 1})


def reversed_lines(book: bytes) -> bytes:
    return b"\n".join(reversed(book.strip().split(b"\n"))) + b"\n"


def fake_executable(path: Path, body: str) -> Path:
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


class Bench:
    """A temp directory with two jars, a book, a fake java and a fake cutechess that run sim_cutechess.py."""

    def __init__(self, test):
        self.dir = Path(tempfile.mkdtemp(prefix="seg-bench-")).resolve()
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.new, self.old = self.dir / "new.jar", self.dir / "old.jar"
        self.new.write_bytes(b"new engine")
        self.old.write_bytes(b"old engine")
        self.book = self.dir / "book.epd"
        self.book.write_bytes(BOOK_200)
        self.run_dir = self.dir / "run"
        (self.dir / "jdk" / "bin").mkdir(parents=True)
        sim_file = TESTS / "sim_cutechess.py"
        fake_executable(self.dir / "jdk" / "bin" / "java", f'exec "{sys.executable}" "{sim_file}" --sim-engine "$@"')
        self.cutechess = fake_executable(self.dir / "cutechess-cli", f'exec "{sys.executable}" "{sim_file}" "$@"')
        patcher = mock.patch.dict(os.environ, {"JAVA": str(self.dir / "jdk"), "CUTECHESS": str(self.cutechess),
                                               "SIM_MODEL": SIM_MODEL, "SIM_ENGINE": "ok"})
        patcher.start()
        test.addCleanup(patcher.stop)
        for name in ("SIM_BREAK", "SIM_BREAK_SEGMENT", "SIM_EDGE"):
            os.environ.pop(name, None)

    def args(self, command, *extra, run_dir=None):
        files = []
        if command in ("prepare", "run"):
            files = ["--new", str(self.new), "--old", str(self.old), "--openings-file", str(self.book)]
        return [command, "--run-dir", str(run_dir or self.run_dir), *files, *extra]

    def prepare_args(self, *extra, seed=11, cap=256, max_time_losses=0, **kw):
        return seg.build_parser().parse_args(self.args("prepare", "--seed", str(seed), "--cap-games", str(cap),
                                                       "--max-time-losses", str(max_time_losses), *extra, **kw))

    def prepare(self, *extra, **kw):
        args = self.prepare_args(*extra, **kw)
        return seg.prepare(args, Path(args.run_dir))


class ScheduleTests(unittest.TestCase):
    def test_segment_games_keep_the_registered_cap(self):
        sizes = seg.segment_games(10000, 32)
        self.assertEqual((len(sizes), sizes[0], sizes[-1], sum(sizes)), (157, 64, 16, 10000))
        self.assertEqual(seg.segment_games(128, 32), [64, 64])
        for cap, pairs in ((0, 32), (101, 32), (100, 0)):
            with self.assertRaises(seg.ConfigError):
                seg.segment_games(cap, pairs)

    def test_slices_partition_the_schedule(self):
        schedule = seg.build_schedule(BOOK_200, seed=5, pairs=100)
        sizes = seg.segment_games(200, 32)
        played = [line for k in range(1, len(sizes) + 1) for line in seg.slice_for(schedule, sizes, k)]
        self.assertEqual(played, schedule)
        self.assertEqual(len({seg.position_key(line) for line in played}), 100)

    def test_schedule_depends_on_the_seed_only(self):
        self.assertEqual(seg.build_schedule(BOOK_200, 5, 100), seg.build_schedule(reversed_lines(BOOK_200), 5, 100))
        self.assertEqual(seg.build_schedule(BOOK_200, 5, 100), seg.build_schedule(BOOK_200.replace(b"\n", b"\r\n"), 5, 100))
        self.assertNotEqual(seg.build_schedule(BOOK_200, 5, 100), seg.build_schedule(BOOK_200, 6, 100))

    def test_schedule_refuses_a_short_or_repeating_book(self):
        for book, pairs in ((BOOK_200, 201), (BOOK_200 + SAME_POSITION_OTHER_COUNTERS, 10)):
            with self.assertRaises(seg.ConfigError):
                seg.build_schedule(book, 5, pairs)


class IdentityTests(unittest.TestCase):
    def test_identity_names_what_changed(self):
        bench = Bench(self)
        bench.prepare()
        run = bench.run_dir

        def check(**changed):
            args = bench.prepare_args()
            for key, value in changed.items():
                setattr(args, key, value)
            manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            seg.check_identity(manifest, run, args)

        check()  # unchanged: accepted
        for path, name in ((bench.new, "new jar"), (bench.old, "old jar"), (bench.book, "openings file"),
                           (run / "schedule.epd", "schedule.epd")):
            original = path.read_bytes()
            path.write_bytes(original[:-1] + b"X")
            with self.assertRaises(seg.ConfigError) as caught:
                check()
            self.assertIn(name, str(caught.exception))
            path.write_bytes(original)
        check()

        manifest_path = run / "manifest.json"
        original = manifest_path.read_bytes()
        manifest = json.loads(original)
        recorded = manifest["tools"]["match_validation.py"]
        manifest_path.write_bytes(original.replace(recorded.encode(), (recorded[:-1] + "g").encode()))
        with self.assertRaises(seg.ConfigError) as caught:
            check()
        self.assertIn("match_validation.py", str(caught.exception))
        self.assertIn("manifest.json", str(caught.exception))
        manifest_path.write_bytes(original)

        with self.assertRaises(seg.ConfigError) as caught:
            check(tc="10+0.1")
        self.assertIn("tc", str(caught.exception))

    def test_prepare_never_overwrites(self):
        bench = Bench(self)
        bench.prepare()
        before = {p.name: p.read_bytes() for p in bench.run_dir.iterdir()}
        with self.assertRaises(seg.ConfigError):
            bench.prepare()
        self.assertEqual(before, {p.name: p.read_bytes() for p in bench.run_dir.iterdir()})

    def test_the_manifest_holds_no_absolute_path(self):
        bench = Bench(self)
        bench.prepare()
        for name in ("manifest.json", "ledger.jsonl"):
            self.assertNotIn(str(bench.dir), (bench.run_dir / name).read_text(encoding="utf-8"))


MANIFEST_0_5_CAP_10000 = {"elo0": 0.0, "elo1": 5.0, "alpha": 0.05, "beta": 0.05, "cap_games": 10000}
ARCHIVES = TESTS.parents[1] / "docs/engineering/investigations/2026-12-15-release-081-qualification-data"


def boundary_counts(archive: str, games: int):
    """W, L, D after every complete boundary of an archived SPRT, in game order, up to its first unterminated game."""
    text = gzip.decompress((ARCHIVES / archive / "out" / "match.pgn.gz").read_bytes()).decode("utf-8", "replace")
    wins = losses = draws = 0
    for number, game in enumerate(seg.rsa.read_pgn(text), start=1):
        if game["Result"] == "*":
            return
        if game["Result"] == "1/2-1/2":
            draws += 1
        elif (game["Result"] == "1-0") == (game["White"] == "NEW"):
            wins += 1
        else:
            losses += 1
        if number % games == 0:
            yield wins, losses, draws


def ledger_with(test, records: int, tail: bytes) -> Path:
    folder = Path(tempfile.mkdtemp(prefix="seg-ledger-"))
    test.addCleanup(shutil.rmtree, folder, True)
    path = folder / "ledger.jsonl"
    for number in range(records):
        seg.RunLog(path).append("session_start", session=number + 1)
    with path.open("ab") as handle:
        handle.write(tail)
    return path


def history(*events):
    """Ledger records after a run_start, from (event, fields) pairs."""
    return [{"seq": i, "event": event, **fields}
            for i, (event, fields) in enumerate([("run_start", {}), *events], start=1)]


START = ("segment_start", {"k": 1, "attempt": 1, "session": 1})
END = ("segment_end", {"k": 1, "attempt": 1, "session": 1, "wins": 3, "losses": 2, "draws": 1, "time_losses": 0})
QUARANTINE = ("segment_quarantined", {"k": 1, "attempt": 1, "reasons": ["x"]})


def resolved(resolution):
    return ("quarantine_resolved", {"k": 1, "attempt": 1, "resolution": resolution, "reason": "x"})


class LedgerTests(unittest.TestCase):
    def test_decision_on_archived_counts(self):
        for counts, llr, state in (((1051, 902, 1224), 2.958, "H1"), ((366, 235, 378), 2.946, "H1"),
                                   ((1836, 1909, 2712), -2.965, "H0"), ((2983, 2895, 4122), 0.393, "CAP")):
            value, decision = seg.decide(*counts, MANIFEST_0_5_CAP_10000)
            self.assertAlmostEqual(value, llr, places=3)
            self.assertEqual(decision, state)

    def test_a_bound_beats_the_cap(self):
        self.assertEqual(seg.decide(1051, 902, 1224, {**MANIFEST_0_5_CAP_10000, "cap_games": 3177})[1], "H1")

    def test_archived_sprts_are_undecided_at_every_complete_boundary(self):
        for archive, boundaries in (("sprt-475-20261213", 49), ("release-081/sprt", 15)):
            counts = list(boundary_counts(archive, 64))
            self.assertEqual(len(counts), boundaries)
            for w, l, d in counts:
                self.assertIsNone(seg.decide(w, l, d, MANIFEST_0_5_CAP_10000)[1])

    def test_torn_tail_is_set_aside(self):
        for tail in (b'{"seq": 4, "ev', b"\x00" * 40):
            path = ledger_with(self, 3, tail)
            self.assertEqual(seg.repair_tail(path).read_bytes(), tail)
            self.assertEqual(len(seg.RunLog(path).records()), 3)
            self.assertIsNone(seg.repair_tail(path))

    def test_an_earlier_torn_file_is_kept(self):
        path = ledger_with(self, 1, b"first")
        first = seg.repair_tail(path)
        with path.open("ab") as handle:
            handle.write(b"second")
        second = seg.repair_tail(path)
        self.assertEqual((first.read_bytes(), second.read_bytes()), (b"first", b"second"))

    def test_a_damaged_line_that_is_not_the_last_still_raises(self):
        path = ledger_with(self, 1, b"garbage\n")
        seg.RunLog(path)
        self.assertIsNone(seg.repair_tail(path))
        with self.assertRaises(seg.ConfigError):
            seg.RunLog(path).records()

    def test_state_counts_committed_segments_only(self):
        state = seg.read_state(history(
            ("session_start", {"session": 1}), START,
            ("segment_discarded", {"k": 1, "attempt": 1, "reason": "x"}),
            ("segment_start", {"k": 1, "attempt": 2, "session": 1}),
            ("segment_end", {**END[1], "attempt": 2, "time_losses": 1}),
            ("segment_start", {"k": 2, "attempt": 1, "session": 1}),
            ("segment_quarantined", {"k": 2, "attempt": 1, "reasons": ["x"]})))
        self.assertEqual((state.wins, state.losses, state.draws, state.games, state.time_losses), (3, 2, 1, 6, 1))
        self.assertEqual((state.next_k, state.attempts, state.discards, state.sessions), (2, {1: 2, 2: 1}, {1: 1}, 1))
        self.assertIsNone(state.dangling)
        self.assertEqual(state.quarantined["k"], 2)

    def test_state_refuses_an_impossible_history(self):
        cases = {
            "second end": (START, END, END),
            "end without start": (END,),
            "k out of order": (("segment_start", {"k": 2, "attempt": 1, "session": 1}),),
            "record after run_end": (("run_end", {"state": "CAP"}), ("session_start", {"session": 2})),
            "start in quarantine": (START, QUARANTINE, ("segment_start", {"k": 1, "attempt": 2, "session": 1})),
            "end in quarantine": (START, QUARANTINE, END),
            "H1 in quarantine": (START, QUARANTINE, ("run_end", {"state": "H1"})),
            "H0 in quarantine": (START, QUARANTINE, ("run_end", {"state": "H0"})),
            "CAP in quarantine": (START, QUARANTINE, ("run_end", {"state": "CAP"})),
            "nothing to resolve": (resolved("replay"),),
            "replay after invalid": (START, QUARANTINE, resolved("invalid"), resolved("replay")),
            "second run_start": (("run_start", {}),),
        }
        for name, events in cases.items():
            with self.subTest(name), self.assertRaises(seg.ConfigError):
                seg.read_state(history(*events))

    def test_an_invalid_resolution_keeps_the_run_blocked(self):
        state = seg.read_state(history(START, QUARANTINE, resolved("invalid")))
        self.assertEqual(state.quarantined["resolution"], "invalid")
        self.assertIsNone(seg.read_state(history(START, QUARANTINE, resolved("replay"))).quarantined)


if __name__ == "__main__":
    unittest.main()
