"""cost.py ROUNDS OUT : processor time (user and system) of the bench, 31 positions to depth 13, for the candidate (new), #640 (fix), #641 (f641) and #641 with the change for rook and bishop against rook (final).
Pinned to one physical core, one build after the other, the order turned by one each round. A diagnostic on WSL. The gate is the native one."""
import json
import os
import re
import resource
import statistics
import subprocess
import sys

JARS = ("new", "fix", "f641", "final")
NET = os.environ["RUN"] + "/empyrean-1.nnue"


def bench(jar, net):
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    p = subprocess.run(["taskset", "-c", "4,5", "java", "-Xms256m", "-Xmx512m", "-XX:+UseSerialGC", "--add-modules", "jdk.incubator.vector", "-jar", f"jars/{jar}.jar", "--bench",
                        *(["--eval-type", "NNUE", "--eval-file", NET] if net else [])], capture_output=True, text=True, check=True)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime, int(re.search(r"Nodes searched\D*([\d,]+)", p.stdout).group(1).replace(",", ""))


rows = []
for i in range(int(sys.argv[1])):
    for net in (False, True):
        for j in JARS[i % 4:] + JARS[:i % 4]:
            t, n = bench(j, net)
            rows.append({"round": i, "net": net, "jar": j, "cpu_s": round(t, 3), "nodes": n})
open(sys.argv[2], "w").write("".join(json.dumps(r) + "\n" for r in rows))
for net in (False, True):
    t = {j: [r["cpu_s"] for r in rows if r["net"] == net and r["jar"] == j] for j in JARS}
    print("Empyrean I" if net else "Classical", "nodes", {r["nodes"] for r in rows if r["net"] == net}, "candidate median", round(statistics.median(t["new"]), 2), "s")
    for j in JARS[1:]:
        q = sorted(x / y for x, y in zip(t[j], t["new"]))
        print("  ", j, "ratio to the candidate, median", round(statistics.median(q), 4), "from", round(q[0], 3), "to", round(q[-1], 3))
