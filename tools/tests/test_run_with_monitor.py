#!/usr/bin/env python3
"""Tests of tools/run_with_monitor.py with a stub command and a stub host counter (no typeperf.exe needed)."""

import contextlib
import io
import json
import shutil
import subprocess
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


def tasklist(*rows):
    """The bytes `tasklist.exe /FO CSV /NH` writes, from (name, memory column as bytes) rows."""
    return b"".join(b'"%s","4","Services","0","%s"\r\n' % (name.encode("ascii"), memory) for name, memory in rows)


class ProcessSample(unittest.TestCase):
    def take(self, stdout, top=10):
        done = subprocess.CompletedProcess([], 0, stdout=stdout, stderr=b"")
        with mock.patch.object(rwm.subprocess, "run", return_value=done):
            return rwm.process_sample(top)

    def test_every_digit_of_the_memory_column_counts_whatever_the_thousands_separator_is(self):
        # comma, dot, and the non-breaking space as the single OEM (0xFF) or ANSI (0xA0) byte or as UTF-8, narrow one included
        for separator in (b",", b".", b"\xff", b"\xa0", b"\xc2\xa0", b"\xe2\x80\xaf"):
            record = self.take(tasklist(("java.exe", b"1" + separator + b"024 K")))
            self.assertEqual([{"name": "java.exe", "count": 1, "working_set_mib": 1.0}], record.get("top"), separator)

    def test_processes_are_grouped_by_name_ordered_by_summed_working_set_and_cut_at_n(self):
        record = self.take(tasklist(("small.exe", b"1,024 K"), ("many.exe", b"2,048 K"), ("big.exe", b"5,120 K"),
                                    ("many.exe", b"2,048 K"), ("many.exe", b"2,048 K")), top=2)
        self.assertEqual([{"name": "many.exe", "count": 3, "working_set_mib": 6.0},
                          {"name": "big.exe", "count": 1, "working_set_mib": 5.0}], record["top"])
        self.assertEqual((5, 12.0), (record["total_processes"], record["total_working_set_mib"]))
        self.assertEqual({"utc", "total_processes", "total_working_set_mib", "top"}, set(record))

    def test_output_without_a_single_process_row_is_an_error_and_not_an_empty_host(self):
        record = self.take(b"INFO: No tasks are running which match the specified criteria.\r\n")
        self.assertEqual({"utc", "error"}, set(record))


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

    def process_lines(self):
        return [json.loads(l) for l in (self.dir / "out" / "processes.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_the_process_sample_is_off_by_default_and_leaves_the_outputs_as_they_were(self):
        with mock.patch.object(rwm.subprocess, "run") as run:
            code, _ = self.run_main(self.stub("sys.exit(7)"))
        self.assertEqual(7, code)
        run.assert_not_called()
        out = self.dir / "out"
        self.assertEqual(["monitor-summary.json", "preflight.json", "pressure.jsonl"], sorted(p.name for p in out.iterdir()))
        self.assertEqual({"command", "started", "started_utc", "finished_utc", "exit_code", "samples", "host_cpu_mean_pct",
                          "host_cpu_max_pct", "host_ram_free_min_mib", "vm_mem_available_min_mib", "vm_swap_used_max_kb",
                          "pswpin_delta", "pswpout_delta"}, set(json.loads((out / "monitor-summary.json").read_text(encoding="utf-8"))))

    def test_a_first_sample_and_a_last_one_after_the_command_are_written_without_waiting_out_the_interval(self):
        done = self.dir / "done.txt"

        def fake(argv, **kwargs):
            name = "after.exe" if done.exists() else "during.exe"
            return subprocess.CompletedProcess(argv, 0, stdout=tasklist((name, b"1,024 K")), stderr=b"")

        with mock.patch.object(rwm.subprocess, "run", fake):
            code, _ = self.run_main(self.stub(f"time.sleep(0.4); pathlib.Path(r'{done}').write_text('x')"),
                                    extra=("--process-top", "3", "--process-interval", "3600"))
        self.assertEqual(0, code)
        self.assertEqual(["during.exe", "after.exe"], [l["top"][0]["name"] for l in self.process_lines()])

    def test_a_sample_is_taken_every_interval(self):
        done = subprocess.CompletedProcess([], 0, stdout=tasklist(("a.exe", b"1,024 K")), stderr=b"")
        with mock.patch.object(rwm.subprocess, "run", return_value=done):
            self.run_main(self.stub("time.sleep(0.4)"), extra=("--process-top", "1", "--process-interval", "0.05"))
        self.assertGreater(len(self.process_lines()), 2)

    def test_a_failing_tasklist_is_recorded_by_type_and_leaves_the_exit_status_alone(self):
        for failure in (FileNotFoundError(str(self.dir)), subprocess.TimeoutExpired("tasklist.exe", 60),
                        subprocess.CalledProcessError(1, "tasklist.exe")):
            shutil.rmtree(self.dir / "out", True)
            with mock.patch.object(rwm.subprocess, "run", side_effect=failure):
                code, _ = self.run_main(self.stub("sys.exit(7)"), extra=("--process-top", "3"))
            self.assertEqual(7, code)
            lines = self.process_lines()
            self.assertEqual(2, len(lines))
            self.assertTrue(all(set(l) == {"utc", "error"} and l["error"] == type(failure).__name__ for l in lines), lines)

    def test_a_non_positive_process_interval_and_a_negative_top_are_usage_errors(self):
        for extra in (("--process-interval", "0"), ("--process-interval", "nan"), ("--process-top", "-1")):
            with self.assertRaises(SystemExit) as raised:
                self.run_main(self.stub("pass"), extra=extra)
            self.assertEqual(rwm.EXIT_WRAPPER, raised.exception.code, extra)
        self.assertFalse(self.marker.exists())


if __name__ == "__main__":
    unittest.main()
