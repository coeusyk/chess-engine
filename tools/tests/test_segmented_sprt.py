"""Tests of tools/segmented_sprt.py. They play no chess: matches come from tools/tests/sim_cutechess.py."""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(TESTS.parent))
import segmented_sprt as seg  # noqa: E402

REAL_LIVE_MATCHES = getattr(seg, "live_matches", None)  # the supervisor tests replace seg.live_matches

RANKS = ["P7", "1P6", "2P5", "3P4", "4P3", "5P2", "6P1", "7P", "N7", "1N6", "2N5", "3N4", "4N3", "5N2", "6N1"]
# 200 textually distinct positions. The simulator does not check that they are legal chess.
LINES = [f"4k3/8/8/8/8/{a}/{b}/4K3 w - - 0 1" for a in RANKS for b in RANKS][:200]
BOOK_200 = ("\n".join(LINES) + "\n").encode()
SAME_POSITION_OTHER_COUNTERS = (LINES[0][:-3] + "7 9\n").encode()
SIM_MODEL = json.dumps({"production": {}, "optimum": {}, "radius": {}, "weight": {}, "scale": 1})


def reversed_lines(book: bytes) -> bytes:
    return b"\n".join(reversed(book.strip().split(b"\n"))) + b"\n"


def fake_executable(path: Path, body: str) -> Path:
    if os.name == "nt":  # a limit of this fixture and not of the supervisor: replace this function to run the tests on Windows
        raise unittest.SkipTest("the fake java and Cute Chess are shell scripts, which Windows cannot start")
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


CLASSICAL = ("--new-option", "EvalType=Classical", "--old-option", "EvalType=Classical")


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
                                                       "--max-time-losses", str(max_time_losses), *CLASSICAL, *extra, **kw))

    def prepare(self, *extra, **kw):
        args = self.prepare_args(*extra, **kw)
        return seg.prepare(args, Path(args.run_dir))

    def run(self, *extra, resume=False, run_dir=None):
        """One supervisor session: (exit status, console output)."""
        args = seg.build_parser().parse_args(self.args("run", *(["--resume"] if resume else []), *extra, run_dir=run_dir))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = seg.run(args, Path(args.run_dir))
        return code, out.getvalue()

    def records(self):
        return seg.RunLog(self.run_dir / "ledger.jsonl").records()

    def state(self):
        return seg.read_state(self.records())

    def counts(self):
        s = self.state()
        return s.wins, s.losses, s.draws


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
        # The damaged line is complete and a valid record follows it, so it is neither a torn tail nor the last line.
        path = ledger_with(self, 1, b'garbage\n{"seq": 3, "event": "session_start", "session": 2}\n')
        self.assertIsNone(seg.repair_tail(path))
        with self.assertRaises(seg.ConfigError):
            seg.RunLog(path).records()

    def test_no_game_counted_is_no_evidence(self):
        self.assertEqual(seg.decide(0, 0, 0, MANIFEST_0_5_CAP_10000), (0.0, None))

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


def score_of_segment(bench, folder: str):
    """W, L, D of NEW in the log of a segment folder, whether or not the supervisor counted it."""
    log = (bench.run_dir / "segments" / folder / "match.log").read_text(encoding="utf-8")
    return tuple(int(x) for x in re.findall(r"^Score of NEW vs OLD: (\d+) - (\d+) - (\d+)", log, re.M)[-1])


class Killed(BaseException):
    """The supervisor dies here: nothing in it can catch this."""


class Trace:
    """What reaches the disk, in order: the identity of every fsynced file and every ledger event."""

    def __init__(self, test):
        self.log = []
        real_fsync, real_append = os.fsync, seg.RunLog.append

        def fsync(fd):
            info = os.fstat(fd)
            self.log.append(("fsync", (info.st_dev, info.st_ino)))
            return real_fsync(fd)

        def append(log, event, **fields):
            self.log.append(("event", event, fields.get("k")))
            return real_append(log, event, **fields)

        for patcher in (mock.patch.object(os, "fsync", fsync), mock.patch.object(seg.RunLog, "append", append)):
            patcher.start()
            test.addCleanup(patcher.stop)

    @staticmethod
    def identity(path):
        info = os.stat(path)
        return info.st_dev, info.st_ino

    def fsynced_before(self, event, k=None):
        """The files fsynced before the first ledger record of that event (and segment), or None if it was never appended."""
        done = set()
        for entry in self.log:
            if entry[0] == "event" and entry[1] == event and entry[2] == k:
                return done
            if entry[0] == "fsync":
                done.add(entry[1])
        return None


class SupervisorCase(unittest.TestCase):
    def setUp(self):
        self.bench = Bench(self)
        self.addCleanup(os.environ.pop, "SIM_BREAK_SEGMENT", None)
        # Under WSL the process list of the Windows host is read, so a real match there would fail these tests.
        patcher = mock.patch.object(seg, "live_matches", return_value=[])
        self.live = patcher.start()
        self.addCleanup(patcher.stop)

    def segment_break(self, text):
        os.environ["SIM_BREAK_SEGMENT"] = text

    def uninterrupted(self, seed=11, cap=256):
        other = Bench(self)
        other.prepare(seed=seed, cap=cap)
        self.assertEqual(other.run()[0], 0)
        return other


class RunTests(SupervisorCase):
    def test_uninterrupted_run_counts_each_opening_twice(self):
        self.bench.prepare()
        code, _ = self.bench.run()
        self.assertEqual(code, 0)
        state = self.bench.state()
        self.assertEqual((len(state.committed), state.games, state.ended["state"]), (4, 256, "CAP"))
        played = Counter(seg.position_key(g["FEN"]) for k in range(1, 5) for g in seg.rsa.read_pgn(
            (self.bench.run_dir / "segments" / f"{k:04d}-attempt-1" / "match.pgn").read_text(encoding="utf-8")))
        schedule = (self.bench.run_dir / "schedule.epd").read_text(encoding="utf-8").splitlines()
        self.assertEqual(played, Counter({seg.position_key(line): 2 for line in schedule}))
        self.assertEqual(len(schedule), 128)
        self.assertEqual(len(seg.rsa.read_pgn((self.bench.run_dir / "match.pgn").read_text(encoding="utf-8"))), 256)

    def test_pause_finishes_the_segment_then_stops(self):
        self.bench.prepare()
        real = seg.launch

        def launch(command, out_path):
            if "0002-attempt-1" in str(out_path):
                (self.bench.run_dir / "PAUSE").write_text("pause\n")
            return real(command, out_path)

        with mock.patch.object(seg, "launch", launch):
            self.assertEqual(self.bench.run()[0], 2)
        state = self.bench.state()
        self.assertEqual((len(state.committed), state.discards, state.dangling), (2, {}, None))
        self.assertFalse((self.bench.run_dir / "PAUSE").exists())
        self.assertEqual(self.bench.records()[-1]["event"], "paused")
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        self.assertEqual(self.bench.counts(), self.uninterrupted().counts())

    def test_a_run_needs_resume_to_continue_a_ledger(self):
        self.bench.prepare()
        (self.bench.run_dir / "PAUSE").write_text("pause\n")
        self.assertEqual(self.bench.run()[0], 2)
        code, output = self.bench.run()
        self.assertEqual(code, 1)
        self.assertIn("--resume", output)
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        self.assertEqual(self.bench.run(resume=True)[0], 0)  # an ended run is reported, not replayed
        self.assertEqual(len(self.bench.state().committed), 4)

    def crossing(self):
        """A run whose bounds are crossed at a late segment: wide hypotheses and true Elo 0 end in H0."""
        os.environ["SIM_EDGE"] = "0"
        self.addCleanup(os.environ.pop, "SIM_EDGE", None)
        self.bench.prepare("--segment-pairs", "8", "--elo1", "100", cap=400)

    def test_decision_wins_over_a_pending_pause(self):
        self.crossing()
        real = seg.launch
        crossing = {}

        def launch(command, out_path):
            if "0001-attempt-1" not in str(out_path):  # the pause is requested in every segment but the first
                (self.bench.run_dir / "PAUSE").write_text("pause\n")
            crossing["folder"] = Path(out_path).parent.name
            return real(command, out_path)

        with mock.patch.object(seg, "launch", launch):
            code = self.bench.run()[0]
            while code == 2:
                code = self.bench.run(resume=True)[0]
        state = self.bench.state()
        self.assertEqual((code, state.ended["state"]), (0, "H0"))
        self.assertGreaterEqual(len(state.committed), 3)
        # A pause was requested in every segment from the second on: it took effect after each one but the last.
        self.assertEqual(len([r for r in self.bench.records() if r["event"] == "paused"]), len(state.committed) - 2)
        self.assertEqual(self.bench.records()[-1]["event"], "run_end")
        self.assertFalse((self.bench.run_dir / "PAUSE").exists())

    def test_time_loss_follows_the_registered_limit(self):
        second, third = Bench(self), Bench(self)  # a Bench clears the simulator's environment, so create them first
        self.segment_break("0001-attempt-1:forfeit")
        self.bench.prepare(max_time_losses=0)
        self.assertEqual(self.bench.run()[0], 3)
        self.assertEqual(self.bench.state().committed, [])

        second.prepare(max_time_losses=1)
        self.assertEqual(second.run()[0], 0)
        committed = second.state().committed
        self.assertEqual([r["time_losses"] for r in committed], [1, 0, 0, 0])
        self.assertEqual(second.state().time_losses, 1)

        self.segment_break("0001-attempt-1:forfeit,0003-attempt-1:forfeit")
        third.prepare(max_time_losses=1)
        self.assertEqual(third.run()[0], 3)
        state = third.state()
        self.assertEqual((len(state.committed), state.time_losses, state.quarantined["k"]), (2, 1, 3))

    def quarantined(self, mode, folder="0002-attempt-1"):
        self.segment_break(f"{folder}:{mode}")
        self.bench.prepare()
        code, output = self.bench.run()
        state = self.bench.state()
        self.assertEqual(code, 3)
        self.assertEqual((len(state.committed), state.quarantined["k"], state.ended), (1, 2, None))
        self.assertNotIn("segment_end", [r["event"] for r in self.bench.records() if r.get("k") == 2])
        record = state.quarantined
        for name, sha in record["files"].items():
            self.assertEqual(seg.sprt_linux.file_sha256(self.bench.run_dir / name), sha)
        self.assertIn("segments/0002-attempt-1/match.pgn", record["files"])
        return state, output

    def test_illegal_move_is_quarantined(self):
        state, _ = self.quarantined("illegal")
        self.assertTrue(any("illegal" in reason for reason in state.quarantined["reasons"]))
        first = state.committed[0]
        self.assertEqual(self.bench.counts(), (first["wins"], first["losses"], first["draws"]))
        self.assertEqual(first["llr"], seg.decide(*self.bench.counts(), json.loads(
            (self.bench.run_dir / "manifest.json").read_text(encoding="utf-8")))[0])

    def test_disconnect_is_quarantined(self):
        state, _ = self.quarantined("abandon")
        self.assertTrue(any("disconnect" in reason for reason in state.quarantined["reasons"]))

    def test_wrong_opening_is_quarantined(self):
        state, _ = self.quarantined("stray")
        self.assertTrue(state.quarantined["reasons"])

    def test_quarantine_hides_the_score(self):
        state, output = self.quarantined("illegal")
        w, l, d = score_of_segment(self.bench, "0002-attempt-1")
        manifest = json.loads((self.bench.run_dir / "manifest.json").read_text(encoding="utf-8"))
        with_it = seg.rsa.cutechess_llr(state.wins + w, state.losses + l, state.draws + d, manifest["elo0"], manifest["elo1"])
        data = seg.summary(self.bench.run_dir)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            self.assertEqual(seg.main(["summary", "--run-dir", str(self.bench.run_dir)]), 0)
        self.assertEqual([q["k"] for q in data["quarantined"]], [2])
        everything = (output + (self.bench.run_dir / "ledger.jsonl").read_text(encoding="utf-8")
                      + json.dumps(data) + seg.format_summary(data) + printed.getvalue()
                      + (self.bench.run_dir / "summary.json").read_text(encoding="utf-8"))
        for form in (f"{w} - {l} - {d}", f"{w}-{l}-{d}", f"{w}/{l}/{d}", f"{with_it:.3f}", f"{with_it:.2f}"):
            self.assertNotIn(form, everything)
        for key in ("wins", "losses", "draws", "llr"):
            self.assertNotIn(key, state.quarantined)

    def test_quarantine_blocks_play(self):
        self.quarantined("illegal")
        with mock.patch.object(seg, "launch", side_effect=AssertionError("nothing may be launched")):
            code, output = self.bench.run(resume=True)
        self.assertEqual(code, 3)
        self.assertIn("quarantine", output)
        self.assertEqual(len(self.bench.state().committed), 1)

    def test_a_crossing_segment_that_is_invalid_decides_nothing(self):
        os.environ["SIM_EDGE"] = "0"
        self.addCleanup(os.environ.pop, "SIM_EDGE", None)
        undamaged = Bench(self)
        undamaged.prepare("--segment-pairs", "8", "--elo1", "100", cap=400)
        self.assertEqual(undamaged.run()[0], 0)
        crossing = len(undamaged.state().committed)  # the segment that ends the run when nothing is wrong with it
        self.assertEqual(undamaged.state().ended["state"], "H0")
        self.assertGreaterEqual(crossing, 2)
        self.segment_break(f"{crossing:04d}-attempt-1:illegal")
        self.bench.prepare("--segment-pairs", "8", "--elo1", "100", cap=400)
        code, _ = self.bench.run()
        state = self.bench.state()
        self.assertEqual((code, state.ended, len(state.committed), state.quarantined["k"]), (3, None, crossing - 1, crossing))

    def test_a_stop_discards_the_segment_and_pauses(self):
        self.segment_break("0002-attempt-1:stop")
        self.bench.prepare()
        code, _ = self.bench.run()
        state = self.bench.state()
        self.assertEqual((code, len(state.committed), state.discards, state.dangling, state.quarantined), (2, 1, {2: 1}, None, None))
        discarded = [r for r in self.bench.records() if r["event"] == "segment_discarded"][0]
        self.assertIn("segments/0002-attempt-1/match.log", discarded["files"])

    def test_a_stop_with_an_illegal_move_is_quarantined(self):
        self.segment_break("0002-attempt-1:stop+illegal")
        self.bench.prepare()
        self.assertEqual(self.bench.run()[0], 3)
        state = self.bench.state()
        self.assertEqual((state.discards, state.quarantined["k"]), ({}, 2))

    def test_commit_flushes_every_evidence_file_and_the_folders_first(self):
        trace = Trace(self)
        self.bench.prepare()
        self.assertEqual(self.bench.run()[0], 0)
        done = trace.fsynced_before("segment_end", 1)
        self.assertIsNotNone(done)
        folder = self.bench.run_dir / "segments" / "0001-attempt-1"
        for name in seg.EVIDENCE:
            self.assertIn(trace.identity(folder / name), done, name)
        if os.name != "nt":  # a directory cannot be opened for fsync on Windows
            for directory in (folder, folder.parent):
                self.assertIn(trace.identity(directory), done, directory.name)

    def test_the_joined_pgn_is_flushed_before_the_run_ends(self):
        trace = Trace(self)
        self.bench.prepare()
        self.assertEqual(self.bench.run()[0], 0)
        done = trace.fsynced_before("run_end")
        self.assertIsNotNone(done)
        self.assertIn(trace.identity(self.bench.run_dir / "match.pgn"), done)

    def test_a_schedule_changed_during_a_session_is_refused(self):
        self.bench.prepare()
        real = seg.launch

        def launch(command, out_path):
            status = real(command, out_path)
            schedule = self.bench.run_dir / "schedule.epd"
            lines = schedule.read_text(encoding="utf-8").splitlines()
            lines[0], lines[1] = lines[1], lines[0]
            schedule.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return status

        with mock.patch.object(seg, "launch", launch):
            code, output = self.bench.run()
        self.assertEqual(code, 1)
        self.assertIn("schedule", output)
        self.assertEqual([r["event"] for r in self.bench.records() if r["event"] in ("segment_end", "segment_quarantined")], [])

    def test_a_jar_that_changes_during_a_segment_is_quarantined(self):
        self.bench.prepare()
        real = seg.launch

        def launch(command, out_path):
            status = real(command, out_path)
            if "0002-attempt-1" in str(out_path):
                self.bench.new.write_bytes(b"another engine")
            return status

        with mock.patch.object(seg, "launch", launch):
            code, output = self.bench.run()
        state = self.bench.state()
        self.assertEqual((code, len(state.committed), state.quarantined["k"]), (3, 1, 2))
        self.assertTrue(any("new jar" in reason for reason in state.quarantined["reasons"]))
        self.assertIn("new jar", output)

    def test_changed_inputs_names_every_jar_and_parameter_file(self):
        parameters = {side: self.bench.dir / f"{side}.params" for side in ("new", "old")}
        for path in parameters.values():
            path.write_text("X=1\n", encoding="utf-8")
        flags = ["--new-param-overrides", str(parameters["new"]), "--old-param-overrides", str(parameters["old"])]
        self.bench.prepare(*flags)
        manifest = json.loads((self.bench.run_dir / "manifest.json").read_text(encoding="utf-8"))
        args = seg.build_parser().parse_args(self.bench.args("run", *flags))
        self.assertEqual(seg.changed_inputs(manifest, args), [])
        for path, label in ((self.bench.new, "new jar"), (self.bench.old, "old jar"), (parameters["new"], "new parameter file"),
                            (parameters["old"], "old parameter file")):
            original = path.read_bytes()
            path.write_bytes(original + b"X")
            self.assertEqual(seg.changed_inputs(manifest, args), [label])
            path.write_bytes(original)


POINTS = ("after segment_start", "mid match", "after match", "after fsync", "after segment_end")


class ResumeTests(SupervisorCase):
    def kill(self, point, segment=2, attempt=1):
        """One session that dies at `point` of the segment. `mid match` leaves a cut archive, as a power loss would."""
        folder = f"{segment:04d}-attempt-{attempt}"
        real_launch, real_append = seg.launch, seg.RunLog.append
        if point == "mid match" and not os.environ.get("SIM_BREAK_SEGMENT"):
            self.segment_break(f"{folder}:cut")

        def launch(command, out_path):
            status = real_launch(command, out_path)
            if point in ("mid match", "after match") and folder in str(out_path):
                raise Killed  # the supervisor dies as soon as the match is over, before it looks at the archive
            return status

        def append(log, event, **fields):
            if event == "segment_start" and point == "after segment_start" and fields["k"] == segment and fields["attempt"] == attempt:
                real_append(log, event, **fields)
                raise Killed
            if event == "segment_end" and fields["k"] == segment and fields["attempt"] == attempt:
                if point == "after fsync":
                    raise Killed
                if point == "after segment_end":
                    real_append(log, event, **fields)
                    raise Killed
            return real_append(log, event, **fields)

        with mock.patch.object(seg, "launch", launch), mock.patch.object(seg.RunLog, "append", append):
            with self.assertRaises(Killed):
                self.bench.run()

    def test_kill_at_every_point_counts_each_segment_once(self):
        reference = self.uninterrupted(seed=11).counts()
        for point in POINTS:
            with self.subTest(point=point):
                bench = self.bench = Bench(self)
                bench.prepare(seed=11)
                self.kill(point)
                os.environ.pop("SIM_BREAK_SEGMENT", None)
                self.assertEqual(bench.run(resume=True)[0], 0)
                state = bench.state()
                self.assertEqual([r["k"] for r in state.committed], [1, 2, 3, 4])
                self.assertEqual(bench.counts(), reference)
                self.assertEqual(state.ended["state"], "CAP")

    def test_a_complete_valid_segment_is_committed_not_replayed(self):
        self.bench.prepare()
        self.kill("after match")
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        state = self.bench.state()
        recovered = [r for r in state.committed if r["recovered"]]
        self.assertEqual([(r["k"], r["attempt"]) for r in recovered], [(2, 1)])
        self.assertEqual((state.discards, state.attempts[2]), ({}, 1))
        self.assertFalse((self.bench.run_dir / "segments" / "0002-attempt-2").exists())

    def test_a_cut_short_segment_is_discarded_and_replayed_in_a_new_folder(self):
        self.bench.prepare()
        self.kill("mid match")
        first = self.bench.run_dir / "segments" / "0002-attempt-1"
        before = {p.name: p.read_bytes() for p in first.iterdir()}
        os.environ.pop("SIM_BREAK_SEGMENT")
        code, output = self.bench.run(resume=True)
        self.assertEqual(code, 0)
        self.assertIn("discarded", output)
        discarded = [r for r in self.bench.records() if r["event"] == "segment_discarded"]
        self.assertEqual([(r["k"], r["attempt"]) for r in discarded], [(2, 1)])
        self.assertTrue(discarded[0]["reason"])
        self.assertEqual(discarded[0]["files"]["segments/0002-attempt-1/match.log"],
                         seg.sprt_linux.file_sha256(first / "match.log"))
        self.assertEqual(before, {p.name: p.read_bytes() for p in first.iterdir()})
        self.assertEqual((self.bench.run_dir / "segments" / "0002-attempt-2" / "openings.epd").read_bytes(),
                         (first / "openings.epd").read_bytes())
        self.assertEqual([r["k"] for r in self.bench.state().committed], [1, 2, 3, 4])

    def test_a_validity_problem_in_a_dangling_segment_is_quarantined(self):
        for point, mode in (("after match", "illegal"), ("mid match", "cut+illegal"), ("after match", "abandon"),
                            ("mid match", "cut+forfeit")):
            with self.subTest(point=point, mode=mode):
                bench = self.bench = Bench(self)
                self.segment_break(f"0002-attempt-1:{mode}")
                bench.prepare()
                self.kill(point)
                os.environ.pop("SIM_BREAK_SEGMENT")
                code, output = bench.run(resume=True)
                state = bench.state()
                self.assertEqual((code, len(state.committed), state.quarantined["k"], state.discards), (3, 1, 2, {}))
                self.assertIn("quarantine", output)

    def test_a_complete_segment_that_fails_another_check_is_quarantined(self):
        self.bench.prepare()
        self.segment_break("0002-attempt-1:stray")
        self.kill("after match")
        os.environ.pop("SIM_BREAK_SEGMENT")
        self.assertEqual(self.bench.run(resume=True)[0], 3)
        self.assertEqual(self.bench.state().quarantined["k"], 2)

    def test_a_segment_interrupted_twice_is_quarantined(self):
        self.bench.prepare()
        self.segment_break("0002-attempt-1:cut,0002-attempt-2:cut")
        self.kill("mid match")
        real_launch = seg.launch

        def launch(command, out_path):
            real_launch(command, out_path)
            raise Killed  # the replay is cut short as well

        with mock.patch.object(seg, "launch", launch), self.assertRaises(Killed):
            self.bench.run(resume=True)
        self.assertEqual(self.bench.state().discards, {2: 1})
        code, _ = self.bench.run(resume=True)
        state = self.bench.state()
        self.assertEqual((code, state.quarantined["k"], state.quarantined["reasons"]), (3, 2, ["interrupted twice"]))

    def test_resume_refuses_while_a_match_is_alive(self):
        self.bench.prepare()
        self.kill("mid match")
        os.environ.pop("SIM_BREAK_SEGMENT")
        before = self.bench.records()
        self.live.return_value = ["cutechess-cli pid 1"]
        with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")), \
                mock.patch.object(os, "kill", side_effect=AssertionError("signalled")):
            code, output = self.bench.run(resume=True)
        self.assertEqual(code, 1)
        self.assertIn("cutechess-cli pid 1", output)
        self.assertEqual(self.bench.records(), before)

    def test_a_changed_committed_pgn_is_refused(self):
        self.bench.prepare()
        real = seg.launch

        def launch(command, out_path):
            (self.bench.run_dir / "PAUSE").write_text("pause\n")
            return real(command, out_path)

        with mock.patch.object(seg, "launch", launch):
            self.assertEqual(self.bench.run()[0], 2)
        pgn = self.bench.run_dir / "segments" / "0001-attempt-1" / "match.pgn"
        pgn.write_bytes(pgn.read_bytes() + b" ")
        before = self.bench.records()
        with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")):
            code, output = self.bench.run(resume=True)
        self.assertEqual(code, 1)
        self.assertIn("segments/0001-attempt-1/match.pgn", output)
        self.assertEqual(self.bench.records(), before)

    def pause_after_first_segment(self):
        self.bench.prepare()
        real = seg.launch

        def launch(command, out_path):
            (self.bench.run_dir / "PAUSE").write_text("pause\n")
            return real(command, out_path)

        with mock.patch.object(seg, "launch", launch):
            self.assertEqual(self.bench.run()[0], 2)

    def edit_records(self, event, change):
        path = self.bench.run_dir / "ledger.jsonl"
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        for record in records:
            if record["event"] == event:
                change(record)
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records), encoding="utf-8")

    def test_a_committed_record_must_match_its_archive(self):
        for name, change in (("wins", lambda r: r.update(wins=r["wins"] + 1)),
                             ("time losses", lambda r: r.update(time_losses=1)),
                             ("evidence file missing from the record", lambda r: r["files"].pop("segments/0001-attempt-1/match.log"))):
            with self.subTest(name):
                self.bench = Bench(self)
                self.pause_after_first_segment()
                self.edit_records("segment_end", change)
                before = self.bench.records()
                with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")):
                    code, output = self.bench.run(resume=True)
                self.assertEqual(code, 1)
                self.assertIn("segment 1", output)
                self.assertEqual(self.bench.records(), before)

    def test_resume_refuses_while_the_launcher_still_holds_its_output(self):
        self.bench.prepare()
        release = self.bench.dir / "release"
        children = []

        class Detached(subprocess.Popen):
            """The launcher keeps running after the supervisor has died: waiting for it raises Killed instead."""

            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                children.append(self)

            def wait(self, *args, **kwargs):
                raise Killed

        def release_children():
            release.write_text("go", encoding="utf-8")
            for child in children:
                subprocess.Popen.wait(child, timeout=60)

        self.addCleanup(release_children)
        holder = [sys.executable, "-c", "import os, sys, time\nend = time.time() + 120\n"
                  "while not os.path.exists(sys.argv[1]) and time.time() < end:\n    time.sleep(0.05)", str(release)]
        real = seg.launch

        def launch(command, out_path):
            with mock.patch.object(subprocess, "Popen", Detached):
                return real(command, out_path)

        with mock.patch.object(seg, "launch", launch), mock.patch.object(seg, "launcher_command", lambda *args: holder):
            with self.assertRaises(Killed):
                self.bench.run()
        self.assertEqual(len(children), 1)
        self.assertEqual(self.bench.state().dangling["k"], 1)
        folder = self.bench.run_dir / "segments" / "0001-attempt-1"
        before = (self.bench.records(), {p.name: p.read_bytes() for p in folder.iterdir()}, sorted(folder.parent.iterdir()))
        with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")), \
                mock.patch.object(os, "kill", side_effect=AssertionError("signalled")):
            code, output = self.bench.run(resume=True)
        self.assertEqual(code, 1)
        self.assertIn("launcher.out", output)
        self.assertEqual(before, (self.bench.records(), {p.name: p.read_bytes() for p in folder.iterdir()},
                                  sorted(folder.parent.iterdir())))
        release_children()
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        state = self.bench.state()
        self.assertEqual((state.discards, [r["k"] for r in state.committed]), ({1: 1}, [1, 2, 3, 4]))

    def test_a_torn_ledger_tail_is_set_aside_and_the_segment_counts_once(self):
        self.bench.prepare()
        self.kill("after segment_end")
        with (self.bench.run_dir / "ledger.jsonl").open("ab") as handle:
            handle.write(b'{"seq": 99, "ev')
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        self.assertEqual((self.bench.run_dir / "ledger.jsonl.torn-1").read_bytes(), b'{"seq": 99, "ev')
        self.assertEqual([r["k"] for r in self.bench.state().committed], [1, 2, 3, 4])

    def test_second_supervisor_is_refused(self):
        self.bench.prepare()
        handle = seg.lock(self.bench.run_dir / "ledger.jsonl")
        self.addCleanup(handle.close)
        with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")):
            code, output = self.bench.run()
        self.assertEqual(code, 1)
        self.assertIn("another process", output)


class ResolveTests(SupervisorCase):
    def quarantined(self, mode="illegal"):
        self.segment_break(f"0002-attempt-1:{mode}")
        self.bench.prepare()
        self.assertEqual(self.bench.run()[0], 3)
        os.environ.pop("SIM_BREAK_SEGMENT")

    def test_resolve_replay_plays_the_same_openings_in_a_new_folder(self):
        self.quarantined()
        first = self.bench.run_dir / "segments" / "0002-attempt-1"
        before = {p.name: p.read_bytes() for p in first.iterdir()}
        seg.resolve(self.bench.run_dir, "replay", "the host ran out of memory")
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        self.assertEqual(before, {p.name: p.read_bytes() for p in first.iterdir()})
        self.assertEqual((self.bench.run_dir / "segments" / "0002-attempt-2" / "openings.epd").read_bytes(),
                         (first / "openings.epd").read_bytes())
        events = [r["event"] for r in self.bench.records()]
        self.assertEqual(events.count("quarantine_resolved"), 1)
        state = self.bench.state()
        self.assertEqual(([r["k"] for r in state.committed], state.quarantined), ([1, 2, 3, 4], None))
        self.assertEqual(self.bench.records()[events.index("quarantine_resolved")]["reason"], "the host ran out of memory")

    def test_resolve_invalid_ends_the_run_unread(self):
        self.quarantined()
        seg.resolve(self.bench.run_dir, "invalid", "an engine played an illegal move")
        last = self.bench.records()[-1]
        self.assertEqual((last["event"], last["state"]), ("run_end", "INVALID"))
        for key in ("wins", "losses", "draws", "llr"):
            self.assertNotIn(key, last)
        code, output = self.bench.run(resume=True)
        self.assertEqual(code, 1)
        self.assertIn("INVALID", output)

    def test_replay_needs_the_quarantined_files_unchanged(self):
        for how in ("changed", "missing"):
            with self.subTest(how):
                self.bench = Bench(self)
                self.quarantined()
                match_log = self.bench.run_dir / "segments" / "0002-attempt-1" / "match.log"
                if how == "changed":
                    match_log.write_bytes(match_log.read_bytes() + b" ")
                else:
                    match_log.unlink()
                before = self.bench.records()
                with self.assertRaises(seg.ConfigError) as caught:
                    seg.resolve(self.bench.run_dir, "replay", "the host ran out of memory")
                self.assertIn("match.log", str(caught.exception))
                self.assertEqual(self.bench.records(), before)
                seg.resolve(self.bench.run_dir, "invalid", "an engine played an illegal move")  # still possible
                self.assertEqual(self.bench.records()[-1]["state"], "INVALID")

    def test_an_invalid_resolution_counts_as_invalid_before_the_run_ends(self):
        self.quarantined()
        real = seg.RunLog.append

        def append(log, event, **fields):
            if event == "run_end":
                raise Killed  # the process dies between quarantine_resolved and run_end
            return real(log, event, **fields)

        with mock.patch.object(seg.RunLog, "append", append), self.assertRaises(Killed):
            seg.resolve(self.bench.run_dir, "invalid", "an engine played an illegal move")
        self.assertEqual(self.bench.records()[-1]["event"], "quarantine_resolved")
        data = seg.summary(self.bench.run_dir)
        self.assertEqual((data["state"], data["abandoned"]), ("INVALID", False))
        for key in ("wins", "losses", "draws", "games", "llr", "games_per_session"):
            self.assertNotIn(key, data)
        self.assertNotIn("LLR", seg.format_summary(data))
        before = self.bench.records()
        with self.assertRaises(seg.ConfigError):
            seg.abandon(self.bench.run_dir, "the candidate was withdrawn")
        self.assertEqual(self.bench.records(), before)
        with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")):
            code, output = self.bench.run(resume=True)
        self.assertEqual(code, 3)
        for word in ("LLR", "games"):
            self.assertNotIn(word, output)
        seg.resolve(self.bench.run_dir, "invalid", "an engine played an illegal move")  # completes the run
        last = self.bench.records()[-1]
        self.assertEqual((last["event"], last["state"]), ("run_end", "INVALID"))
        self.assertEqual(seg.summary(self.bench.run_dir)["state"], "INVALID")

    def test_resolve_needs_an_open_quarantine_and_a_reason(self):
        plain = Bench(self)
        plain.prepare()
        for resolution, reason in (("replay", "a reason"), ("invalid", "a reason")):
            with self.assertRaises(seg.ConfigError):
                seg.resolve(plain.run_dir, resolution, reason)  # nothing is quarantined
        self.assertEqual(len(plain.records()), 1)
        self.quarantined()
        for resolution, reason in (("replay", ""), ("invalid", "   "), ("count", "a reason")):
            with self.assertRaises(seg.ConfigError):
                seg.resolve(self.bench.run_dir, resolution, reason)
        count = len(self.bench.records())
        seg.resolve(self.bench.run_dir, "replay", "a reason")
        with self.assertRaises(seg.ConfigError):
            seg.resolve(self.bench.run_dir, "replay", "a second time")
        self.assertEqual(len(self.bench.records()), count + 1)

    def test_there_is_no_resolution_that_counts_the_segment(self):
        self.quarantined()
        with self.assertRaises(seg.ConfigError):
            seg.resolve(self.bench.run_dir, "count", "the score looks fine")
        self.assertEqual([r["k"] for r in self.bench.state().committed], [1])


ABSOLUTE_PATH = re.compile(r"(?<![\w.])(?:/(?:tmp|home|mnt|usr|var|opt|etc)/|[A-Za-z]:[\\/])")


class ReportTests(SupervisorCase):
    def pause_in_segment(self, folder="0002-attempt-1"):
        real = seg.launch

        def launch(command, out_path):
            if folder in str(out_path):
                (self.bench.run_dir / "PAUSE").write_text("pause\n")
            return real(command, out_path)

        return mock.patch.object(seg, "launch", launch)

    def test_summary_of_a_paused_run_is_interrupted(self):
        self.bench.prepare()
        with self.pause_in_segment():
            self.assertEqual(self.bench.run()[0], 2)
        data = seg.summary(self.bench.run_dir)
        state = self.bench.state()
        self.assertEqual((data["state"], data["games"], data["segments_committed"]), ("INTERRUPTED", 128, 2))
        self.assertEqual((data["wins"], data["losses"], data["draws"]), self.bench.counts())
        self.assertAlmostEqual(data["llr"], seg.decide(*self.bench.counts(), json.loads(
            (self.bench.run_dir / "manifest.json").read_text(encoding="utf-8")))[0])
        self.assertEqual(data["games_per_session"], {"1": 128})
        self.assertIn("INTERRUPTED", seg.format_summary(data))
        self.assertEqual(state.ended, None)

    def test_summary_of_a_finished_run_names_its_decision_and_each_session(self):
        self.bench.prepare()
        with self.pause_in_segment():
            self.assertEqual(self.bench.run()[0], 2)
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        data = seg.summary(self.bench.run_dir)
        self.assertEqual((data["state"], data["games"], data["games_per_session"]), ("CAP", 256, {"1": 128, "2": 128}))
        self.assertEqual(json.loads((self.bench.run_dir / "summary.json").read_text(encoding="utf-8")), data)

    def test_summary_lists_every_discard_quarantine_resolution_and_recovered_segment(self):
        self.bench.prepare()
        self.segment_break("0001-attempt-1:stop,0003-attempt-1:illegal")
        self.assertEqual(self.bench.run()[0], 2)  # segment 1 is discarded
        self.assertEqual(self.bench.run(resume=True)[0], 3)  # segment 3 is quarantined
        seg.resolve(self.bench.run_dir, "replay", "the host ran out of memory")
        self.assertEqual(self.bench.run(resume=True)[0], 0)
        data = seg.summary(self.bench.run_dir)
        self.assertEqual([(d["k"], d["attempt"]) for d in data["discarded"]], [(1, 1)])
        self.assertEqual([(q["k"], q["attempt"]) for q in data["quarantined"]], [(3, 1)])
        self.assertEqual([(r["k"], r["resolution"], r["reason"]) for r in data["resolved"]], [(3, "replay", "the host ran out of memory")])
        self.assertEqual(data["recovered"], [])
        self.assertEqual(data["state"], "CAP")
        text = seg.format_summary(data)
        for word in ("discarded", "quarantined", "resolved"):
            self.assertIn(word, text)

    def test_summary_of_an_invalid_run_reads_no_counts(self):
        self.segment_break("0002-attempt-1:illegal")
        self.bench.prepare()
        self.assertEqual(self.bench.run()[0], 3)
        seg.resolve(self.bench.run_dir, "invalid", "an engine played an illegal move")
        data = seg.summary(self.bench.run_dir)
        self.assertEqual(data["state"], "INVALID")
        for key in ("wins", "losses", "draws", "games", "llr", "games_per_session"):
            self.assertNotIn(key, data)
        text = seg.format_summary(data)
        self.assertIn("INVALID", text)
        self.assertNotIn("LLR", text)

    def test_abandoned_run_cannot_resume(self):
        self.bench.prepare()
        with self.pause_in_segment():
            self.assertEqual(self.bench.run()[0], 2)
        with self.assertRaises(seg.ConfigError):
            seg.abandon(self.bench.run_dir, "  ")
        seg.abandon(self.bench.run_dir, "the candidate was withdrawn")
        self.assertEqual(self.bench.records()[-1]["state"], "ABANDONED")
        with mock.patch.object(seg, "launch", side_effect=AssertionError("launched")):
            code, output = self.bench.run(resume=True)
        self.assertEqual(code, 1)
        self.assertIn("ABANDONED", output)
        data = seg.summary(self.bench.run_dir)
        self.assertEqual((data["state"], data["abandoned"]), ("INTERRUPTED", True))
        with self.assertRaises(seg.ConfigError):
            seg.abandon(self.bench.run_dir, "again")

    def test_pause_publishes_a_finished_file_by_replacing(self):
        self.bench.prepare()
        real, seen = os.replace, []

        def replace(source, target):
            seen.append((Path(source), Path(target), Path(source).read_text(encoding="utf-8")))
            return real(source, target)

        with mock.patch.object(os, "replace", replace), contextlib.redirect_stdout(io.StringIO()):
            seg.pause(self.bench.run_dir)
        self.assertEqual(len(seen), 1)
        source, target, text = seen[0]
        self.assertEqual((target, source.parent), (self.bench.run_dir / "PAUSE", self.bench.run_dir))
        self.assertNotEqual(source, target)
        self.assertTrue(text)
        self.assertEqual(sorted(p.name for p in self.bench.run_dir.iterdir() if p.name.startswith("PAUSE")), ["PAUSE"])

    def test_summary_and_ledger_contain_no_absolute_path(self):
        self.bench.prepare()
        self.segment_break("0001-attempt-1:stop,0003-attempt-1:illegal")
        self.bench.run()
        self.bench.run(resume=True)
        seg.resolve(self.bench.run_dir, "replay", "see /tmp/somewhere/log.txt and C:\\Users\\x\\log.txt")
        self.bench.run(resume=True)
        seg.summary(self.bench.run_dir)
        for name in ("ledger.jsonl", "manifest.json", "summary.json"):
            text = (self.bench.run_dir / name).read_text(encoding="utf-8")
            self.assertNotIn(str(self.bench.dir), text, name)
            self.assertIsNone(ABSOLUTE_PATH.search(text), name)
        self.assertIsNone(ABSOLUTE_PATH.search(seg.format_summary(seg.summary(self.bench.run_dir))))

    def test_joined_pgn_has_every_committed_game_once(self):
        self.bench.prepare()
        self.assertEqual(self.bench.run()[0], 0)
        joined = seg.rsa.read_pgn((self.bench.run_dir / "match.pgn").read_text(encoding="utf-8"))
        parts = [g for r in self.bench.state().committed for g in seg.rsa.read_pgn(
            (self.bench.run_dir / "segments" / f"{r['k']:04d}-attempt-{r['attempt']}" / "match.pgn").read_text(encoding="utf-8"))]
        key = lambda g: (seg.position_key(g["FEN"]), g["White"], g["Result"], g["GameStartTime"])  # noqa: E731
        self.assertEqual(len(joined), 256)
        self.assertEqual([key(g) for g in joined], [key(g) for g in parts])

    def test_the_command_line_covers_every_command(self):
        def main(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = seg.main(list(argv))
            return code, out.getvalue()

        self.segment_break("0002-attempt-1:illegal")
        run_dir = ["--run-dir", str(self.bench.run_dir)]
        files = ["--new", str(self.bench.new), "--old", str(self.bench.old), "--openings-file", str(self.bench.book)]
        settings = ["--seed", "11", "--cap-games", "256", "--max-time-losses", "0"]
        for options in ((), CLASSICAL[:2], CLASSICAL[2:], CLASSICAL[:2] + ("--old-option", "EvalType=NNUE"),
                        CLASSICAL[:2] + ("--old-option", "evaltype=Classical")):
            code, out = main("prepare", *run_dir, *files, *settings, *options)
            self.assertEqual(code, 1)
            self.assertIn("both sides need the option EvalType=Classical", out)
        self.assertEqual(main("prepare", *run_dir, *files, *settings, *CLASSICAL)[0], 0)
        self.assertEqual(main("prepare", *run_dir, *files, *settings, *CLASSICAL)[0], 1)
        self.assertEqual(main("pause", *run_dir)[0], 0)
        self.assertTrue((self.bench.run_dir / "PAUSE").exists())
        self.assertEqual(main("run", *run_dir, *files)[0], 2)  # the pause requested before the first segment is taken at once
        self.assertEqual(main("run", *run_dir, *files, "--resume")[0], 3)
        code, output = main("summary", *run_dir)
        self.assertEqual(code, 0)
        self.assertIn("INTERRUPTED", output)
        self.assertEqual(main("resolve", *run_dir, "--replay", "--reason", "a cause outside both engines")[0], 0)
        self.assertEqual(main("run", *run_dir, *files, "--resume")[0], 0)
        self.assertEqual(main("abandon", *run_dir, "--reason", "too late")[0], 1)  # a decided run is not abandoned

    @unittest.skipIf(os.name == "nt", "the guard is for the Linux Python under WSL and never applies to the Windows Python")
    def test_wsl_refuses_to_write_a_ledger_on_a_windows_drive(self):
        self.bench.prepare()
        mount = self.bench.dir / "mnt"
        windows_run = mount / "c" / "run"
        shutil.copytree(self.bench.run_dir, windows_run)
        with mock.patch.object(seg, "WINDOWS_MOUNT", mount), mock.patch.object(seg.sprt_linux, "is_wsl", return_value=True):
            args = self.bench.prepare_args(run_dir=mount / "c" / "other")
            with self.assertRaises(seg.ConfigError):
                seg.prepare(args, Path(args.run_dir))
            self.assertFalse((mount / "c" / "other").exists())
            code, output = self.bench.run(run_dir=windows_run)
            self.assertEqual(code, 1)
            self.assertIn("/mnt", output)
            for call in (lambda: seg.resolve(windows_run, "replay", "a reason"), lambda: seg.abandon(windows_run, "a reason")):
                with self.assertRaises(seg.ConfigError):
                    call()
            before = (windows_run / "ledger.jsonl").read_bytes()
            seg.pause(windows_run)
            self.assertTrue((windows_run / "PAUSE").exists())
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                self.assertEqual(seg.main(["summary", "--run-dir", str(windows_run)]), 0)
            self.assertIn("INTERRUPTED", printed.getvalue())
            self.assertFalse((windows_run / "summary.json").exists())  # printed, not written
            self.assertEqual((windows_run / "ledger.jsonl").read_bytes(), before)
        with mock.patch.object(seg, "WINDOWS_MOUNT", mount), mock.patch.object(seg.sprt_linux, "is_wsl", return_value=False), \
                contextlib.redirect_stdout(io.StringIO()):
            seg.main(["summary", "--run-dir", str(windows_run)])  # outside WSL a folder below that path is an ordinary one
            self.assertTrue((windows_run / "summary.json").exists())


class LiveMatchTests(unittest.TestCase):
    """The real live_matches, which the other tests replace."""

    def check(self, code, out="", is_wsl=False, side_effect=None):
        with mock.patch.object(seg.sprt_linux, "is_wsl", return_value=is_wsl), mock.patch.object(os, "name", "posix"), \
                mock.patch.object(seg.subprocess, "run", side_effect=side_effect,
                                  return_value=subprocess.CompletedProcess([], code, out, "")) as run:
            return REAL_LIVE_MATCHES(), run

    def test_nothing_alive(self):
        self.assertEqual(self.check(1)[0], [])

    def test_a_live_match_is_named(self):
        found, run = self.check(0, "123\n456\n")
        self.assertEqual(found, ["cutechess-cli pid 123", "cutechess-cli pid 456"])
        self.assertEqual(run.call_args.args[0], ["pgrep", "-x", "cutechess-cli"])

    def test_a_command_that_cannot_run_counts_as_alive(self):
        self.assertTrue(self.check(0, side_effect=OSError)[0])
        self.assertTrue(self.check(2)[0])  # pgrep failed for another reason than "no process"

    def test_wsl_also_reads_the_windows_process_list(self):
        found, run = self.check(0, '"cutechess-cli.exe","4242","Console","1","20,000 K"\n', is_wsl=True)
        self.assertEqual([call.args[0][0] for call in run.call_args_list], ["pgrep", "tasklist.exe"])
        self.assertTrue(any("4242" in line for line in found))


if __name__ == "__main__":
    unittest.main()
