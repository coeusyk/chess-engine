"""Summarize the A2 microbenchmark screen.

    python summarize_screen.py screen-v0-v7.txt screen-v0-v5-v8.txt superword-v6.txt

For every variant (and, in the diagnostic file, every JVM flag) prints the mismatch counts, the MiB allocated over the
first 100,000 calls per JVM, the steady-state ns per call per JVM, their median, and the ratio to V0's median within
the same file.
"""
import collections
import re
import statistics
import sys

for path in sys.argv[1:]:
    rows = collections.defaultdict(list)
    for line in open(path):
        kv = dict(re.findall(r"(\w+)=(\S+)", line))
        parts = line.split()
        key = f"{parts[0]} {parts[1]}" if line.startswith("flag=") else parts[1]
        rows[key].append(kv)
    v0 = rows.get("V0")
    base = statistics.median(float(k["ns_per_call_median"]) for k in v0) if v0 else None
    print(f"== {path}")
    for key in sorted(rows):
        ks = rows[key]
        med = statistics.median(float(k["ns_per_call_median"]) for k in ks)
        ratio = f" ratio_to_V0={med / base:.2f}" if base else ""
        print(f"{key}: mismatches={[k['mismatches'] for k in ks]}"
              f" first100k_MiB={[round(int(k['first100k_bytes']) / 2 ** 20, 1) for k in ks]}"
              f" ns_per_call={[k['ns_per_call_median'] for k in ks]} median={med:.1f}{ratio}"
              f" steady_bytes={[k['steady_bytes'] for k in ks]}")
