#!/usr/bin/env python3
"""Run a command under exclusive VEX_LOCK and append a JSONL reservation record."""
import datetime
import json
import pathlib
import subprocess
import sys

def utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def main():
    log_file, purpose = pathlib.Path(sys.argv[1]), sys.argv[2]
    cmd = sys.argv[3:]
    lock = "../vex-host.lock"
    full = ["flock", "-x", "-w", "3600", lock] + cmd
    t0 = utc()
    rc = subprocess.call(full)
    t1 = utc()
    rec = {"purpose": purpose, "start_utc": t0, "end_utc": t1, "lock": "exclusive", "command": " ".join(full), "exit_code": rc}
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with open(log_file, "a") as f:
        f.write(json.dumps(rec) + "\n")
    sys.exit(rc)

if __name__ == "__main__":
    main()
