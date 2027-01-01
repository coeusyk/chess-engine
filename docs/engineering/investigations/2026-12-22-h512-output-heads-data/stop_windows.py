#!/usr/bin/env python3
"""Stop one Windows process tree by its id and write the marker only after the process is gone.

usage: stop_windows.py PID EXPECTED_NAME MARKER REASON

The watcher of the stage B match wrote its marker before the stop was known to have worked. Here the name is compared first, so that a reused id
is never stopped. The stop is tried three times. Without success there is no marker and the exit status is 1.
"""
import csv
import pathlib
import subprocess
import sys
import time


def name_of(pid):
    done = subprocess.run(["tasklist.exe", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=True)
    rows = [r for r in csv.reader(done.stdout.decode("utf-8", "replace").splitlines()) if len(r) == 5 and r[1] == str(pid)]
    return rows[0][0] if rows else None


def stop(pid, expected, marker, reason, tries=3):
    if (name_of(pid) or "").lower() != expected.lower():  # Windows names have no fixed case
        print(f"{pid} is {name_of(pid)}, not {expected}: nothing stopped")
        return 1
    for _ in range(tries):
        subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        time.sleep(2)
        if name_of(pid) is None:
            pathlib.Path(marker).write_text(reason + "\n")
            return 0
    print(f"{pid} is still running after {tries} attempts")
    return 1


if __name__ == "__main__":
    raise SystemExit(stop(int(sys.argv[1]), *sys.argv[2:5]))
