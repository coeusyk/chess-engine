"""Twelve searches in one process: speed of every search, when the allocation is high, and the working set after 20 idle seconds.  python3 -I game.py EXPERIMENT"""
import json, re, sys
from pathlib import Path
from statistics import median
P = re.compile(r"\[([\d.]+)s\].*Pause (?:Young|Full).*? (\d+)M->(\d+)M\(")
arms = {}
for l in open(f"{sys.argv[1]}/runs.jsonl"):
    r = json.loads(l); t = Path(f"gc/{r['arm'].replace(' ', '_')}-r{r['round']}.log").read_text(errors="replace")
    ev = [(float(a) * 1000, int(b), int(c)) for a, b, c in P.findall(t)]
    gos = [m for m in r["marks"] if str(m["step"]).startswith("go")]
    rate = []
    for m in gos:
        a, b = m["ms"] - 1000, m["ms"]; x = [e for e in ev if a <= e[0] <= b]; prev = next((e[2] for e in reversed(ev) if e[0] < a), 0); s = 0
        for e in x: s += e[1] - prev; prev = e[2]
        rate.append(s)
    nps = [int((re.search(r" nps (\d+)", m["info"]) or [0, 0])[1]) for m in gos]
    arms.setdefault(r["arm"], []).append((rate, nps, r["marks"][-1]["ws"], r["peak"]))
for a, rows in arms.items():
    print(a)
    for rate, nps, idle, peak in rows:
        print("   MiB per search", " ".join(f"{x:6}" for x in rate), "| median nps of searches 2 to 12", round(median(nps[1:])), f"| peak {peak:.0f}, after 20 idle seconds {idle:.0f}")
