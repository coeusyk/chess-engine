"""Joins runs.jsonl of memdiag.py with the G1 log of every run and prints one row per arm.

    python3 -I analyze.py EXPERIMENT [GC_DIR]

From the log of each run: young collections, the largest heap use (before a collection or at exit), the committed heap at its largest, the eden size that G1 allowed at the
end, and the garbage, which is every byte allocated on the Java heap: the sum of (use before a collection - use after the one before) plus what was added up to the exit.
"""
import json
import re
import sys
from pathlib import Path
from statistics import median

PAUSE = re.compile(r"Pause (Young|Full|Remark|Cleanup).*? (\d+)M->(\d+)M\((\d+)M\) ([\d.]+)ms")


def log(path):
    if not path.exists():
        return None
    text = path.read_text(errors="replace")
    young, before_max, committed, allocated, last, pause_ms, last_gc = 0, 0, 0, 0, 0, 0.0, None
    for line in text.splitlines():
        if m := PAUSE.search(line):
            kind, before, after, total, ms = m[1], int(m[2]), int(m[3]), int(m[4]), float(m[5])
            allocated += before - last
            last, before_max, committed, pause_ms = after, max(before_max, before), max(committed, total), pause_ms + ms
            if kind == "Young":
                young, last_gc = young + 1, float(re.match(r"\[([\d.]+)s", line)[1])
    exit_use = [int(k) // 1024 for k in re.findall(r"garbage-first heap\s+total \d+K, used (\d+)K", text)]
    exit_total = [int(k) // 1024 for k in re.findall(r"garbage-first heap\s+total (\d+)K", text)]
    used = exit_use[-1] if exit_use else last
    eden = re.findall(r"Eden regions: \d+->\d+\((\d+)\)", text)
    region = re.search(r"Heap Region Size: (\d+)M", text)
    return {"young": young, "garbage": allocated + used - last, "heap_max": max(before_max, used), "committed": max([committed, *exit_total]), "exit": used, "pause_ms": round(pause_ms, 1),
            "eden_allowed": int(eden[-1]) * int(region[1]) if eden and region else 0, "last_gc": last_gc}


def main():
    folder, gc = Path(sys.argv[1]), Path(sys.argv[2] if len(sys.argv) > 2 else "gc")
    arms = {}
    for line in (folder / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        r["log"] = log(gc / f"{r['arm'].replace(' ', '_')}-r{r['round']}.log")
        arms.setdefault(r["arm"], []).append(r)
    print(f"{'arm':22} n | peak working set median (min to max) | private | ms  | garbage MiB median (max) | heap in use, largest | committed | eden allowed | young GCs | pauses ms | peak - heap")
    for name, rows in arms.items():
        peak = [r["peak"] for r in rows]
        head = f"{name:22} {len(rows):2} | {median(peak):6.0f} ({min(peak):5.0f} to {max(peak):5.0f}) | {median(r['marks'][-1]['peak_private'] for r in rows):5.0f} | {median(r['ms'] for r in rows):5.0f} |"
        logs = [r["log"] for r in rows if r["log"]]
        if logs:
            col = lambda k: [x[k] for x in logs]  # noqa: E731
            head += (f" {median(col('garbage')):5.0f} ({max(col('garbage')):5.0f}) | {median(col('heap_max')):5.0f} ({max(col('heap_max')):4.0f}) | {median(col('committed')):5.0f} ({max(col('committed')):4.0f}) | "
                     f"{median(col('eden_allowed')):4.0f} ({max(col('eden_allowed')):4.0f}) | {median(col('young')):4.1f} ({max(col('young'))}) | {median(col('pause_ms')):5.1f} | "
                     f"{median(r['peak'] - r['log']['heap_max'] for r in rows if r['log']):5.0f}")
        print(head)


if __name__ == "__main__":
    main()
