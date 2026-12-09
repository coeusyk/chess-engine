#!/usr/bin/env python3
"""Tests of tools/run_with_monitor.py with a stub command and a stub host counter (no typeperf.exe needed)."""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import run_with_monitor as rwm  # noqa: E402


def host(cpu, ram):
    return lambda count: [(cpu, ram)] * count


@unittest.skipUnless(Path("/proc/meminfo").is_file(), "needs a Linux /proc")
class RunWithMonitor(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="rwm-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.marker = self.dir / "started.txt"

    def run_main(self, command, cpu=5.0, ram=9000.0, extra=()):
        argv = ["--out-dir", str(self.dir / "out"), "--interval", "0.05", "--preflight-samples", "3", *extra, "--", *command]
        with mock.patch.object(rwm, "read_host", host(cpu, ram)), contextlib.redirect_stderr(io.StringIO()) as err:
            code = rwm.main(argv)
        return code, err.getvalue()

    def stub(self, body):
        return [sys.executable, "-c", f"import pathlib, sys, time; pathlib.Path(r'{self.marker}').write_text('x'); {body}"]

    def test_the_childs_exit_code_comes_back_and_the_samples_and_the_minimum_are_written(self):
        code, _ = self.run_main(self.stub("time.sleep(0.4); sys.exit(7)"))
        self.assertEqual(7, code)
        out = self.dir / "out"
        gate = json.loads((out / "preflight.json").read_text(encoding="utf-8"))
        self.assertTrue(gate["passed"])
        self.assertEqual(3, gate["window_samples"])
        lines = [json.loads(l) for l in (out / "pressure.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertGreaterEqual(len(lines), 2)
        self.assertTrue(all(l["host_ram_free_mib"] == 9000.0 and "vm_swap_used_kb" in l and "loadavg" in l for l in lines))
        summary = json.loads((out / "monitor-summary.json").read_text(encoding="utf-8"))
        self.assertEqual((7, True, Path(sys.executable).name), (summary["exit_code"], summary["started"], summary["command"]))
        self.assertEqual(9000.0, summary["host_ram_free_min_mib"])
        self.assertEqual(len(lines), summary["samples"])
        self.assertNotIn(str(self.dir), json.dumps(summary), "no local path in the summary")

    def test_a_failing_preflight_starts_nothing_and_has_its_own_exit_code(self):
        for cpu, ram in ((40.0, 9000.0), (5.0, 1000.0)):
            self.marker.unlink(missing_ok=True)
            code, err = self.run_main(self.stub("pass"), cpu=cpu, ram=ram)
            self.assertEqual(rwm.EXIT_PREFLIGHT, code)
            self.assertFalse(self.marker.exists(), "the command must not start")
            self.assertFalse(json.loads((self.dir / "out" / "preflight.json").read_text(encoding="utf-8"))["passed"])
            self.assertFalse(json.loads((self.dir / "out" / "monitor-summary.json").read_text(encoding="utf-8"))["started"])
        self.assertNotEqual(rwm.EXIT_PREFLIGHT, rwm.EXIT_WRAPPER)

    def test_unreadable_host_counters_fail_closed_and_the_ram_floor_is_adjustable(self):
        with mock.patch.object(rwm, "read_host", lambda count: []), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rwm.EXIT_PREFLIGHT, rwm.main(["--out-dir", str(self.dir / "o"), "--", sys.executable, "-c", "pass"]))
        code, _ = self.run_main(self.stub("pass"), ram=5000.0, extra=("--min-free-mib", "8192"))
        self.assertEqual(rwm.EXIT_PREFLIGHT, code)
        code, _ = self.run_main(self.stub("pass"), ram=5000.0)   # the default floor is 4,096 MiB
        self.assertEqual(0, code)

    def test_a_missing_command_and_a_missing_program_are_wrapper_failures(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                rwm.main(["--out-dir", str(self.dir / "o")])
        self.assertEqual(rwm.EXIT_WRAPPER, raised.exception.code)
        code, _ = self.run_main([str(self.dir / "no-such-program")])
        self.assertEqual(rwm.EXIT_WRAPPER, code)
        summary = json.loads((self.dir / "out" / "monitor-summary.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["started"])


if __name__ == "__main__":
    unittest.main()
