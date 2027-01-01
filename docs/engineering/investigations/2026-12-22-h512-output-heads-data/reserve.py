#!/usr/bin/env python3
"""Run one command under the host lock and record what it cost: wall time and processor time of the whole process tree.

usage: reserve.py {x,s} {cpu,gpu} PURPOSE -- COMMAND [ARG ...]

x is the exclusive reservation of docs/engineering/host-reservation.md, s the shared one. VEX_LOCK names the lock file and LEDGER
the JSONL file. Before the command starts, the ledger is added up, and nothing runs once a budget of the protocol is used up:
"gpu" entries count their whole wall time (loading and hashing included), "cpu" entries their user plus system time.
"""
import datetime
import fcntl
import json
import os
import pathlib
import resource
import subprocess
import sys
import time

GPU_HOURS, CPU_HOURS = 2.5, 4.0


def spent(ledger):
    rows = [json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
    return (sum(r["wall_s"] for r in rows if r["kind"] == "gpu") / 3600, sum(r["cpu_s"] for r in rows if r["kind"] == "cpu") / 3600)


def main():
    mode, kind, purpose, dashes, *command = sys.argv[1:]
    assert mode in "xs" and kind in ("cpu", "gpu") and dashes == "--" and command, __doc__
    ledger = pathlib.Path(os.environ["LEDGER"])
    ledger.parent.mkdir(parents=True, exist_ok=True)
    gpu, cpu = spent(ledger)
    if gpu >= GPU_HOURS or cpu >= CPU_HOURS:
        raise SystemExit(f"budget used up: {gpu:.3f} GPU hours, {cpu:.3f} CPU hours")
    with open(os.environ["VEX_LOCK"], "a") as lock:
        for _ in range(3600):
            try:
                fcntl.flock(lock, (fcntl.LOCK_EX if mode == "x" else fcntl.LOCK_SH) | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(1)
        else:
            raise SystemExit("no reservation within an hour")
        utc = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        start, t0 = utc(), time.monotonic()
        code = subprocess.call(command)
        wall, use = time.monotonic() - t0, resource.getrusage(resource.RUSAGE_CHILDREN)
        row = {"purpose": purpose, "lock": "exclusive" if mode == "x" else "shared", "kind": kind, "start_utc": start, "end_utc": utc(),
               "wall_s": round(wall, 1), "cpu_s": round(use.ru_utime + use.ru_stime, 1), "exit_code": code}
        with ledger.open("a") as f:
            f.write(json.dumps(row) + "\n")
    gpu, cpu = spent(ledger)
    print(f"[reserve] {purpose}: exit {code}, {row['wall_s']} s wall, {row['cpu_s']} s processor. Total {gpu:.3f} GPU hours, {cpu:.3f} CPU hours", file=sys.stderr)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
