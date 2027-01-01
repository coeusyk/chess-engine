#!/usr/bin/env python3
"""Is the host quiet before a match, and was it quiet while the match ran? For matches and native timing sessions after 2026-12-22.

  quiet_host.py check                      refuse (exit 1) when other work uses the WSL machine, seen for 60 s
  quiet_host.py record OUT.jsonl -- CMD    run CMD and write every 30 s how busy the WSL machine was (measured, reported only)
  quiet_host.py judge MONITOR_DIR [REC]    the verdict from pressure.jsonl and monitor-summary.json of tools/run_with_monitor.py

What a sample of run_with_monitor.py holds, and what it cannot show:
  loadavg       one-minute load of the WSL machine: a decaying average of the number of tasks that run or wait. It is not a utilisation, it
                lags (a burst stays visible for a minute or two, a short one is diluted), and it does not see Windows programs at all
  host_cpu_pct  mean processor use of the whole host in 2 one-second readings, so about 2 of every 32 s. It includes the match itself
Neither is the processor time that other work took. The two limits are a proxy for it: a Windows program that keeps fewer than about 4 of the 16
threads busy stays below them, and a burst between two samples can be missed. `record` measures the busy time of the WSL machine without a gap.
It is written next to the verdict and does not change it.
"""
import datetime
import json
import os
import pathlib
import subprocess
import sys
import threading
import time

LOAD_MAX, CPU_MAX, SHARE_MAX = 0.5, 70.0, 0.05
STEP_S, GAP_S = 32.0, 48.0  # the monitor waits 30 s after a sample that takes 2 s; a longer gap than 1.5 steps has lost samples
CHECK_S, OTHER_CPU_S = 60, 1.0


def when(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").timestamp()


def judge(samples, started, finished):
    """Every sample from the start to the end of the monitored command counts, the first and the last minute as well.

    A sample without a host reading is disturbed. So is every sample that a gap of more than 48 s has lost, before the first and after the last
    one included. More than 5 percent disturbed samples, or no sample at all, make the match invalid."""
    kinds = {"load": 0, "host_cpu": 0, "no_reading": 0, "lost": 0}
    disturbed = 0
    for s in samples:
        why = [k for k, bad in (("load", float(s["loadavg"].split()[0]) > LOAD_MAX), ("no_reading", s["host_cpu_pct"] is None),
                                ("host_cpu", s["host_cpu_pct"] is not None and s["host_cpu_pct"] > CPU_MAX)) if bad]
        disturbed += bool(why)
        for k in why:
            kinds[k] += 1
    marks = [when(started), *(when(s["utc"]) for s in samples), when(finished)]
    assert marks == sorted(marks), "samples out of order or outside the run"
    kinds["lost"] = sum(max(1, round((b - a) / STEP_S) - 1) for a, b in zip(marks, marks[1:]) if b - a > GAP_S)
    total, disturbed = len(samples) + kinds["lost"], disturbed + kinds["lost"]
    share = disturbed / total if total else 1.0
    return {"samples": len(samples), "expected_with_lost": total, "disturbed": disturbed, "by_reason": kinds, "share": round(share, 4), "limit": SHARE_MAX,
            "valid": bool(samples) and share <= SHARE_MAX}


def cpu_by_process():
    """{(pid, start): (seconds, working folder, name)} of the processes of this user in the WSL machine."""
    out, tick = {}, os.sysconf("SC_CLK_TCK")
    for p in pathlib.Path("/proc").iterdir():
        try:
            if p.name.isdigit():
                name, rest = (p / "stat").read_text().split("(", 1)[1].rsplit(")", 1)
                f = rest.split()
                out[p.name, f[19]] = ((int(f[11]) + int(f[12])) / tick, os.readlink(p / "cwd"), name)
        except OSError:  # it has ended, or it belongs to the system
            pass
    return out


def others(before, after, own):
    """Processes outside the own folders that used more than a second of processor time between the two readings."""
    used = {k: (t - before.get(k, (0,))[0], cwd, name) for k, (t, cwd, name) in after.items()}
    return sorted(((round(t, 2), name) for t, cwd, name in used.values() if t > OTHER_CPU_S and not any(cwd == o or cwd.startswith(o + "/") for o in own)), reverse=True)


def busy():
    """(busy, all) jiffies of the WSL machine since its start."""
    f = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
    return sum(f) - f[3] - f[4], sum(f)


def record(path, command, step=30.0):
    done, last = threading.Event(), [busy(), time.time()]

    def loop():
        with open(path, "a") as f:
            while True:
                ended = done.wait(step)
                (b, a), t = busy(), time.time()
                f.write(json.dumps({"utc": datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "seconds": round(t - last[1], 1),
                                    "wsl_busy_threads": round((b - last[0][0]) / max(1, a - last[0][1]) * os.cpu_count(), 3), "load_1min": os.getloadavg()[0]}) + "\n")
                f.flush()
                last[:] = (b, a), t
                if ended:
                    return
    thread = threading.Thread(target=loop)
    thread.start()
    try:
        return subprocess.call(command)
    finally:
        done.set()
        thread.join()


def main():
    what, *rest = sys.argv[1:]
    if what == "check":
        here = pathlib.Path(__file__).resolve().parents[4]
        own = [str(p) for p in here.parent.iterdir() if p.name.startswith(("chess-engine", "vex-"))]
        before = cpu_by_process()
        time.sleep(CHECK_S)
        found = others(before, cpu_by_process(), own)
        print(f"{len(found)} other processes used more than {OTHER_CPU_S} s of processor time in {CHECK_S} s: {found}" if found else "quiet")
        raise SystemExit(bool(found))
    if what == "record":
        raise SystemExit(record(rest[0], rest[2:]))
    folder = pathlib.Path(rest[0])
    summary = json.loads((folder / "monitor-summary.json").read_text())
    path = folder / "pressure.jsonl"
    samples = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    result = judge(samples, summary["started_utc"], summary["finished_utc"])
    if len(rest) > 1:
        rows = [json.loads(x) for x in pathlib.Path(rest[1]).read_text().splitlines()]
        result["measured_wsl_busy_threads"] = {"mean": round(sum(r["wsl_busy_threads"] * r["seconds"] for r in rows) / sum(r["seconds"] for r in rows), 3), "largest": max(r["wsl_busy_threads"] for r in rows)}
    print(json.dumps(result, indent=1))
    raise SystemExit(not result["valid"])


if __name__ == "__main__":
    main()
