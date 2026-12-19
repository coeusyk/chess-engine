"""Summarize a JFR recording's allocation samples and GC events.

    python jfr_summary.py RECORDING.jfr

Runs `jfr print --json --stack-depth 30` (the JDK's `jfr` tool must be on PATH) and prints the sampled allocation
weight by time, by class, and by the first three engine frames, then the GC heap summaries. The raw recordings are
not kept with the evidence because they embed the host's system properties and paths.
"""
import collections
import datetime
import json
import subprocess
import sys


def ts(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def events(path, names):
    out = subprocess.run(["jfr", "print", "--json", "--stack-depth", "30", "--events", names, path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["recording"]["events"]


rec = sys.argv[1]
alloc = events(rec, "jdk.ObjectAllocationSample")
gc = events(rec, "jdk.GCHeapSummary")
t0 = min(ts(e["values"]["startTime"]) for e in alloc)
mib = 1 << 20
bytime, bycls, bysite = collections.Counter(), collections.Counter(), collections.Counter()
for e in alloc:
    v = e["values"]
    w = v["weight"]
    bytime[round((ts(v["startTime"]) - t0).total_seconds(), 1)] += w
    bycls[v["objectClass"]["name"]] += w
    frames = (v.get("stackTrace") or {}).get("frames", [])
    own = [f"{f['method']['type']['name'].split('/')[-1]}.{f['method']['name']}:{f['lineNumber']}"
           for f in frames if "coeusyk" in f["method"]["type"]["name"]]
    bysite[" <- ".join(own[:3]) or "(no engine frame in 30)"] += w
print(f"{rec}: {len(alloc)} allocation samples, total sampled weight {sum(bytime.values()) / mib:.1f} MiB")
print("by time from the first sample (s): " + ", ".join(f"{k}: {v / mib:.1f}" for k, v in sorted(bytime.items()) if v >= mib / 2))
print("by class (MiB): " + ", ".join(f"{k} {v / mib:.1f}" for k, v in bycls.most_common(6)))
print("by engine call site (MiB):")
for k, v in bysite.most_common(8):
    print(f"  {v / mib:7.1f}  {k}")
print("GC heap summaries (s from the first sample, when, heap used MiB): " + ", ".join(
    f"({(ts(e['values']['startTime']) - t0).total_seconds():.2f}, {e['values']['when']}, {e['values']['heapUsed'] / mib:.1f})"
    for e in gc))
