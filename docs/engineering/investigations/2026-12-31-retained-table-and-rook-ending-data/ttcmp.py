"""ttcmp.py DIR [REFERENCE ...]: wins and plies of every configuration of a folder, paired against the references."""
import json
import sys
from pathlib import Path

from paired import sign_flip

runs = {p.stem: {r["fen"]: r for r in map(json.loads, p.open())} for p in sorted(Path(sys.argv[1]).glob("*.jsonl"))}
refs = [r for r in sys.argv[2:] if r in runs]
for name, g in sorted(runs.items(), key=lambda kv: sum(r["plies"] for r in kv[1].values()) / len(kv[1])):
    won = {f for f in g if g[f]["result"] == "completed win"}
    line = f"{name:14s} n {len(g):3d} won {len(won):3d} plies {sum(g[f]['plies'] for f in won) / max(1, len(won)):5.1f} longest {max((g[f]['plies'] for f in won), default=0):3d}"
    for ref in refs:
        o = runs[ref]
        d = [g[f]["plies"] - o[f]["plies"] for f in won if f in o and o[f]["result"] == "completed win"]
        line += f" | {ref} {sum(d) / max(1, len(d)):+6.1f} p {sign_flip(d, 5000) if any(d) else 1:.4f}"
    print(line)
