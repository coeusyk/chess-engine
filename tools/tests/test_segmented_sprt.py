"""Tests of tools/segmented_sprt.py. They play no chess: matches come from tools/tests/sim_cutechess.py."""

from __future__ import annotations

import contextlib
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


if __name__ == "__main__":
    unittest.main()
