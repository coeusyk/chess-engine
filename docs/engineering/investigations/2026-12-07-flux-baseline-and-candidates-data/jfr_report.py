"""Self and inclusive method shares of a JFR recording's execution samples. Usage: jfr_report.py FILE.jfr [method ...]"""
import collections
import re
import subprocess
import sys

out = subprocess.run(["jfr", "print", "--events", "jdk.ExecutionSample", sys.argv[1]], capture_output=True, text=True, check=True).stdout
events = out.split("jdk.ExecutionSample {")[1:]
top, incl, callers, truncated = collections.Counter(), collections.Counter(), collections.Counter(), 0
watch = sys.argv[2:]
for e in events:
    names = [c.split(".")[-1] + "." + m for c, m in re.findall(r"^\s+([\w.$<>]+)\.([\w$<>]+)\(.*?\)\s+line:", e, re.M)]
    if not names:
        continue
    truncated += "truncated = true" in e
    top[names[0]] += 1
    incl.update(set(names))
    for w in watch:
        for i, name in enumerate(names):
            if name == w:
                callers[(w, names[i + 1] if i + 1 < len(names) else "(stack ends)")] += 1
                break
n = len(events)
print(f"samples {n}, truncated stacks {truncated}")
print("--- self")
for k, v in top.most_common(20):
    print(f"{100 * v / n:5.1f}% {k}")
print("--- inclusive (lower bounds when stacks are truncated)")
for k, v in incl.most_common(22):
    print(f"{100 * v / n:5.1f}% {k}")
for w in watch:
    print(f"--- {w}: {100 * incl[w] / n:.1f}% inclusive, by caller")
    for (a, b), v in callers.most_common():
        if a == w and v > n * 0.003:
            print(f"{100 * v / n:5.1f}% <- {b}")
