"""Good and bad mode of every arm, with exact counts, from the heap log.  python3 -I modes.py EXPERIMENT"""
import json, re, sys
from pathlib import Path
from statistics import median
P = re.compile(r"\[([\d.]+)s\].*Pause (?:Young|Full).*? (\d+)M->(\d+)M\((\d+)M\) ([\d.]+)ms")
arms = {}
for l in open(f"{sys.argv[1]}/runs.jsonl"):
    r = json.loads(l); f = Path(f"gc/{r['arm'].replace(' ', '_')}-r{r['round']}.log")
    t = f.read_text(errors="replace") if f.exists() else ""
    ev = [(float(a), int(b), int(c)) for a, b, c, _, _ in P.findall(t)]
    used = re.findall(r"(?:garbage-first heap|def new generation|PSYoungGen)\s+total (?:reserved \d+K, committed )?(\d+)K, used (\d+)K", t)
    info = r["marks"][-1]["info"]; nps = int((re.search(r" nps (\d+)", info) or [0, 0])[1])
    late = [e for e in ev if e[0] > 2]; last = next((e[2] for e in reversed(ev) if e[0] <= 2), 0); alloc = 0
    for e in late: alloc += e[1] - last; last = e[2]
    if used: alloc += int(used[-1][1]) // 1024 - last
    end = max([float(x) for x in re.findall(r"\[([\d.]+)s\]", t)] or [3])
    arms.setdefault(r["arm"], []).append((alloc / max(end - 2, .1), nps, r["peak"]))
print(f"{'arm':26} bad mode | peak median (max) | MiB/s after 2 s, good / bad | nps good / bad")
for a, x in arms.items():
    g, b = [i for i in x if i[0] <= 500], [i for i in x if i[0] > 500]
    m = lambda rows, k: f"{median(i[k] for i in rows):7.0f}" if rows else "      -"
    print(f"{a:26} {len(b):2} of {len(x):2} | {median(i[2] for i in x):5.0f} ({max(i[2] for i in x):5.0f}) | {m(g, 0)} / {m(b, 0)} | {m(g, 1)} / {m(b, 1)}")
