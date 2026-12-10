"""Regression tests for the cleanup of cutechess-cli's engines in tools/sprt_linux.py (POSIX).

A fake cutechess-cli starts a long-lived child, the way cutechess-cli starts an engine, and then ends. The launcher must not
leave that child running, whatever way the fake ended, and must not touch a process it did not start. Nothing here starts
Cute Chess or an engine."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("sprt_linux_cleanup_under_test", ROOT / "tools/sprt_linux.py")
assert spec is not None and spec.loader is not None
sprt_linux = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sprt_linux)

FAKE = """
import os, subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # an engine has its own pipes
open(sys.argv[1], "w").write(str(child.pid))
print("Started game 1", flush=True)
mode = sys.argv[2]
if mode == "crash":
    os._exit(3)
if mode == "finish":
    sys.exit(0)
time.sleep(120)
"""


def alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/stat") as stat:
            return stat.read().rsplit(")", 1)[1].split()[0] != "Z"  # a zombie is dead, it only waits to be reaped
    except (FileNotFoundError, ProcessLookupError):  # the process can exit between the open and the read
        return False


def wait_dead(pid: int, seconds: float = 5.0) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if not alive(pid):
            return True
        time.sleep(0.05)
    return not alive(pid)


@unittest.skipUnless(os.name == "posix" and Path("/proc").is_dir(), "needs POSIX process groups and /proc")
class EngineCleanup(unittest.TestCase):
    def run_fake(self, mode: str):
        with tempfile.TemporaryDirectory() as tmp:
            script, pidfile, log = Path(tmp) / "fake.py", Path(tmp) / "child.pid", Path(tmp) / "match.log"
            script.write_text(FAKE)
            code = sprt_linux.stream_cutechess(sys.executable, [str(script), str(pidfile), mode], str(log))
            return code, int(pidfile.read_text()), log.read_text()

    def test_an_engine_left_behind_when_cutechess_crashes_is_killed(self):
        code, child, log = self.run_fake("crash")
        self.assertEqual(code, 3)
        self.assertIn("Started game 1", log)
        self.assertTrue(wait_dead(child), "the engine of a crashed cutechess-cli is still running")

    def test_an_engine_left_behind_after_a_normal_exit_is_killed(self):
        code, child, _ = self.run_fake("finish")
        self.assertEqual(code, 0)
        self.assertTrue(wait_dead(child), "a straggler of a finished cutechess-cli is still running")

    def test_an_unrelated_process_is_left_alone(self):
        bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            self.run_fake("crash")
            self.assertTrue(alive(bystander.pid), "a process the launcher did not start was killed")
        finally:
            bystander.kill()
            bystander.wait()

    def test_the_stop_path_still_ends_a_running_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            script, pidfile, log = Path(tmp) / "fake.py", Path(tmp) / "child.pid", Path(tmp) / "match.log"
            script.write_text(FAKE)
            stop = {}
            Path(str(log) + ".stop").write_text("")
            os.utime(str(log) + ".stop", (time.time() + 60, time.time() + 60))
            with self.assertRaises(sprt_linux.LauncherError):  # a stop requested before launch means nothing is launched
                sprt_linux.stream_cutechess(sys.executable, [str(script), str(pidfile), "hang"], str(log), stop)
            self.assertFalse(pidfile.exists())


class FakeKernel:
    """Stands in for kernel32: records the calls so the failure paths can be checked on any platform."""
    def __init__(self, create=1234, assign=True, error=5):
        self.create, self.assign, self.error, self.closed, self.assigned = create, assign, error, [], []

    def CreateJobObjectW(self, *_):
        return self.create

    def AssignProcessToJobObject(self, job, handle):
        self.assigned.append((job, handle))
        return self.assign

    def CloseHandle(self, handle):
        self.closed.append(handle)

    def GetLastError(self):
        return self.error


class JobFailsClosed(unittest.TestCase):
    def test_a_job_that_cannot_be_created_raises_with_the_error_code(self):
        kernel = FakeKernel(create=0, error=5)
        with self.assertRaisesRegex(sprt_linux.LauncherError, r"create a Windows Job Object \(error 5\).*stopped"):
            sprt_linux.job_for(77, kernel)
        self.assertEqual(kernel.assigned, [])
        self.assertEqual(kernel.closed, [])

    def test_a_failed_assignment_closes_the_job_it_created_and_raises(self):
        kernel = FakeKernel(assign=False, error=87)
        with self.assertRaisesRegex(sprt_linux.LauncherError, r"error 87.*stopped"):
            sprt_linux.job_for(77, kernel)
        self.assertEqual(kernel.assigned, [(1234, 77)])
        self.assertEqual(kernel.closed, [1234])

    def test_success_returns_the_job_and_leaves_it_open(self):
        kernel = FakeKernel()
        self.assertEqual(sprt_linux.job_for(77, kernel), 1234)
        self.assertEqual(kernel.closed, [])


@unittest.skipUnless(os.name == "posix" and Path("/proc").is_dir(), "needs POSIX process groups and /proc")
class FailedJobStopsTheMatch(unittest.TestCase):
    def test_cutechess_is_stopped_and_the_error_surfaces_when_the_job_cannot_be_made(self):
        with tempfile.TemporaryDirectory() as tmp:
            script, pidfile, log = Path(tmp) / "fake.py", Path(tmp) / "child.pid", Path(tmp) / "match.log"
            script.write_text(FAKE)
            original = sprt_linux.attach_job

            def failing(_process):
                for _ in range(100):  # the fake writes its child's pid first, so the child exists when the job fails
                    if pidfile.exists():
                        break
                    time.sleep(0.05)
                raise sprt_linux.LauncherError("no job")

            sprt_linux.attach_job = failing
            try:
                with self.assertRaisesRegex(sprt_linux.LauncherError, "no job"):
                    sprt_linux.stream_cutechess(sys.executable, [str(script), str(pidfile), "hang"], str(log))
            finally:
                sprt_linux.attach_job = original
            self.assertTrue(wait_dead(int(pidfile.read_text())), "the engine of the stopped cutechess-cli is still running")
            self.assertFalse(Path(str(log) + ".stop").exists())


if __name__ == "__main__":
    unittest.main()
