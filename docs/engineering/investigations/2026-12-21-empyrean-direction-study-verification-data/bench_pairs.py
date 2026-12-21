"""WSL diagnostic: depth 13 bench of several (jar, network) pairs in rotating rounds. Prints and stores JSON.

usage: bench_pairs.py OUT.json ROUNDS name=jar,net ...
"""
import json
import re
import statistics
import subprocess
import sys

out, rounds = sys.argv[1], int(sys.argv[2])
variants = {}
for spec in sys.argv[3:]:
    name, rest = spec.split("=", 1)
    variants[name] = rest.split(",")
names = list(variants)
runs = []


def bench(jar, net):
    cmd = ["/usr/bin/time", "-v"] if subprocess.run(["test", "-x", "/usr/bin/time"]).returncode == 0 else []
    r = subprocess.run(cmd + ["java", "--add-modules", "jdk.incubator.vector", "-jar", jar, "--bench-raw", "13",
                              "--bench-timing", "--eval-type", "NNUE", "--eval-file", net], capture_output=True, text=True)
    txt = r.stdout + r.stderr
    m = re.search(r"Search-only:\s*(\d+) ns \| nodes=(\d+) \| qnodes=(\d+)", txt)
    per = [int(x) for x in re.findall(r"\d+/31\s+nodes=(\d+)", txt)]
    rss = re.search(r"Maximum resident set size \(kbytes\): (\d+)", txt)
    return {"ms": int(m[1]) / 1e6, "nodes": int(m[2]), "qnodes": int(m[3]), "per": per,
            "rss_mib": int(rss[1]) / 1024 if rss else None}


for n in names:  # one discarded warm-up run each
    bench(*variants[n])
for i in range(rounds):
    order = names[i % len(names):] + names[:i % len(names)]
    row = {n: bench(*variants[n]) for n in order}
    runs.append(row)
json.dump(runs, open(out, "w"))
for n in names:
    ms = [r[n]["ms"] for r in runs]
    print(f"{n:22s} nodes={runs[0][n]['nodes']} qnodes={runs[0][n]['qnodes']} same={len({r[n]['nodes'] for r in runs}) == 1} "
          f"ms med={statistics.median(ms):.0f} [{min(ms):.0f}..{max(ms):.0f}] ns/node={statistics.median(ms) * 1e6 / runs[0][n]['nodes']:.0f} "
          f"ns/(node+qnode)={statistics.median(ms) * 1e6 / (runs[0][n]['nodes'] + runs[0][n]['qnodes']):.0f} p23={runs[0][n]['per'][22]} rss={runs[0][n]['rss_mib']}")
