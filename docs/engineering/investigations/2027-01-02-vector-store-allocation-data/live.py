"""Heap left after each run's last young collection (the live objects plus what had not been collected yet), per arm.  python3 -I live.py EXPERIMENT"""
import json, re, sys
from pathlib import Path
from statistics import median
arms = {}
for l in open(f"{sys.argv[1]}/runs.jsonl"):
    r = json.loads(l); f = Path(f"gc/{r['arm'].replace(' ', '_')}-r{r['round']}.log")
    if f.exists() and (x := re.findall(r"Pause Young.*? \d+M->(\d+)M\(", f.read_text(errors="replace"))): arms.setdefault(r["arm"], []).append(int(x[-1]))
for a, x in arms.items(): print(f"{a:24} {len(x):2} runs, after the last collection {median(x):4.0f} ({min(x)} to {max(x)}) MiB")
