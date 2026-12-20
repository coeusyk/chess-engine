"""Summarize the native memory diagnostics written by mem-series.ps1.

    python analyze_mem.py OUT_DIR

Prints, per variant: the median peak working set and time to bestmove; for the 30-second runs, the working set and
private bytes at fixed times; for the Native Memory Tracking runs, the committed size and the peak per category at
exit; for the GC-log runs, the number of collections and the heap summary at exit.
"""
import json
import os
import re
import statistics
import sys
import zipfile

out = sys.argv[1]


def load(name):
    for path in (os.path.join(out, name + ".json"), os.path.join(out, "results-" + name + ".json")):
        if os.path.exists(path):
            return json.load(open(path, encoding="utf-8-sig"))
    return None


def at(samples, t):
    """Working set and private bytes of the last sample at or before t ms."""
    best = None
    for s in samples:
        if s[0] <= t:
            best = s
    return best


for name in ["e1", "e3", "e3jfr", "e4", "e5", "e6", "e2"]:
    d = load(name)
    if not d:
        continue
    print(f"== {name}")
    by = {}
    for r in d["records"]:
        by.setdefault(r["variant"], []).append(r)
    for v, rs in by.items():
        peaks = [r["peak_mib"] for r in rs]
        line = f"{v:20s} n={len(rs)} peak median {statistics.median(peaks):6.1f} range {min(peaks)}-{max(peaks)} ms median {statistics.median(r['ms'] for r in rs):7.0f}"
        if name == "e2":
            cols = []
            for t in (500, 1000, 2000, 5000, 10000, 20000, 29000):
                w = [at(r["samples"], t) for r in rs]
                w = [x for x in w if x]
                cols.append(f"{t // 1000 if t >= 1000 else t / 1000}s ws {statistics.median(x[1] for x in w):.0f} pr {statistics.median(x[2] for x in w):.0f}")
            line += "\n    " + "; ".join(cols)
            late = [statistics.median(s[1] for s in r["samples"] if s[0] >= 10000) for r in rs]
            line += f"\n    median working set over 10 to 30 s per run: {late}; end ws {[r['ws_end_mib'] for r in rs]} private {[r['private_end_mib'] for r in rs]}"
        print(line)
        if v.endswith("-nmt"):
            for r in rs[:1]:
                # The JVM prints these counters in bytes here (no unit suffix).
                text = (r["output"] or "").replace("\r", "")
                for m in re.finditer(r"^-\s+(.+?) \(reserved=(\d+), committed=(\d+)\)(.*?)(?=^-|\Z)", text, re.M | re.S):
                    cat, res, com, body = m.groups()
                    peaks = re.findall(r"\((malloc|arena)=(\d+) #\d+\) \(peak=(\d+) #\d+\)", body)
                    extra = " ".join(f"{k}={int(a) / 2**20:.1f} MiB peak={int(p) / 2**20:.1f} MiB" for k, a, p in peaks)
                    if int(com) >= 2**19 or extra:
                        print(f"    {cat:28s} committed {int(com) / 2**20:8.1f} MiB  {extra}")
                tot = re.search(r"Total: reserved=(\d+), committed=(\d+)", text)
                if tot:
                    print(f"    Total committed {int(tot.group(2)) / 2**20:.1f} MiB")

logs = {f: open(os.path.join(out, f), encoding="utf-8", errors="replace").read()
        for f in os.listdir(out) if f.startswith("gc-") and f.endswith(".log")}
if os.path.exists(os.path.join(out, "gc-logs.zip")):
    with zipfile.ZipFile(os.path.join(out, "gc-logs.zip")) as z:
        logs.update({n: z.read(n).decode("utf-8", "replace") for n in z.namelist()})
for f, text in sorted(logs.items()):
    if f.endswith("-r1.log"):
        pauses = re.findall(r"Pause Young.*?(\d+)M->(\d+)M\((\d+)M\)", text)
        exit_heap = re.findall(r"garbage-first heap\s+total (?:reserved )?(\d+)K, (?:committed (\d+)K, )?used (\d+)K", text)
        young = re.findall(r"region size (\d+)K, (\d+) young \((\d+)K\), (\d+) survivors", text)
        print(f"{f}: young pauses {pauses}; heap at exit {exit_heap[-1:]} ; young regions at exit {young[-1:]}")
