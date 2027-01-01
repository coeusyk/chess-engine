#!/usr/bin/env python3
"""Did other work on the host change the games? Splits a match at a time and compares the two parts. Descriptive only.

For each part: host samples of run_with_monitor.py, and from the PGN the mean depth and time of the first 40 plies of every game
that ended in it, per side. Contention for the processor would show as less depth in the same time.

usage: host_windows.py --pgn match.pgn --pressure monitor/pressure.jsonl --split 2026-12-22T17:06:06Z [--out OUT.json]
"""
import argparse
import datetime
import json
import re
import statistics

COMMENT = re.compile(r"\{[+-]?M?\d+(?:\.\d+)?/(\d+)\s+([\d.]+)s")
INDIA = datetime.timezone(datetime.timedelta(hours=5, minutes=30))  # the PGN has the local time of the match host

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--pgn", required=True)
ap.add_argument("--pressure", required=True)
ap.add_argument("--split", required=True)
ap.add_argument("--out")
a = ap.parse_args()
split = datetime.datetime.fromisoformat(a.split)

with open(a.pressure, encoding="utf-8") as f:
    samples = [json.loads(line) for line in f]
with open(a.pgn, encoding="utf-8") as f:
    blocks = [b for b in re.split(r"(?m)^(?=\[Event )", f.read()) if b.strip()]

report = {"split_utc": a.split}
for part, inside in (("before", lambda t: t < split), ("after", lambda t: t >= split)):
    host = [s for s in samples if inside(datetime.datetime.fromisoformat(s["utc"]))]
    plies, games = {"NEW": [], "OLD": []}, 0
    for block in blocks:
        tag = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', block))
        if tag["Result"] == "*":
            continue
        end = datetime.datetime.fromisoformat(tag["GameEndTime"].split(" ")[0]).replace(tzinfo=INDIA)
        if inside(end):
            games += 1
            for ply, (depth, seconds) in enumerate(COMMENT.findall(block)[:40]):
                plies[tag["White" if ply % 2 == 0 else "Black"]].append((int(depth), float(seconds)))
    report[part] = {
        "host_samples": len(host), "host_cpu_mean_pct": round(statistics.mean(s["host_cpu_pct"] for s in host), 1),
        "host_cpu_max_pct": round(max(s["host_cpu_pct"] for s in host), 1),
        "host_ram_free_min_mib": min(s["host_ram_free_mib"] for s in host),
        "wsl_load1_max": max(float(s["loadavg"].split()[0]) for s in host), "finished_games": games,
        "first_40_plies": {side: {"mean_depth": round(statistics.mean(d for d, _ in v), 3),
                                  "mean_seconds": round(statistics.mean(t for _, t in v), 4)} for side, v in plies.items()}}
text = json.dumps(report, indent=1)
print(text)
if a.out:
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(text + "\n")
