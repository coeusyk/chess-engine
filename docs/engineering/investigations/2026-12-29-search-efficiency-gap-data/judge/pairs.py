"""Distinct (position, move) pairs of finished runs: python -I pairs.py OUT.tsv RUNFILE ...

Only positions of corpus/quality.tsv are judged; the tablebase set is scored by its own table.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
fen = dict(l.split("\t") for l in (HERE / "corpus/quality.tsv").read_text().split("\n") if l)
only = {int(b) for b in os.environ.get("BUDGETS", "").split(",") if b}
pairs = {}
for f in sys.argv[2:]:
    for line in open(f):
        r = json.loads(line)
        if r["id"] in fen and (not only or r["budget"] in only):
            pairs.setdefault((r["id"], r["move"]), 0)
            pairs[r["id"], r["move"]] += 1
Path(sys.argv[1]).write_text("".join(f"{i}\t{fen[i]}\t{m}\n" for i, m in sorted(pairs)))
print(len(pairs), "pairs,", len({i for i, _ in pairs}), "positions,", sum(pairs.values()), "choices")
