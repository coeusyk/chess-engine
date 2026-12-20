"""Supplementary control sets for slice B1, matched on ply and depth (not part of the registered I-R runs).

Usage: python build_matched.py POSID CLS_TSV TRACE_ERR RFP_DUMP OUTDIR
For each position in S, one random reverse futility exit of the whole search is drawn with the same ply and the same
remaining depth as one of that position's own exits (a position cut at depths 2 and 3 draws from exits at either),
excluding S and every exit revision 3 classed as on the track. Seeds 1, 2, 3. Writes OUTDIR/M-POSID-seedN.txt.
"""
import csv
import random
import re
import sys
from pathlib import Path

posid, cls, trace, dump, out = sys.argv[1:6]
out = Path(out)
LINE = re.compile(r"^T it=(\d+) pass=(\d+) ply=(\d+) path=(\S*) .* h=([0-9a-f]+) exit=RFP ")
hash_of = {}
for line in open(trace):
    m = LINE.match(line)
    if m:
        hash_of[(int(m.group(1)), int(m.group(2)), m.group(4))] = m.group(5)
S = [l.strip() for l in open(out / f"S-{posid}.txt") if l.strip()]
rows = list(csv.DictReader(open(cls), delimiter="\t"))
shape = {h: set() for h in S}
banned = set(S)
for r in rows:
    h = hash_of[(int(r["it"]), int(r["pass"]), r["path"])]
    if r["sf_mate"] == "1":
        banned.add(h)
    if h in shape:
        shape[h].add((int(r["ply"]), int(r["depth"])))
by_shape = {}
for line in open(dump):
    h, ply, depth = line.split()
    if h not in banned:
        by_shape.setdefault((int(ply), int(depth)), set()).add(h)
for seed in (1, 2, 3):
    rng, pick = random.Random(seed), []
    for h in S:
        pool = sorted(set().union(*(by_shape.get(s, set()) for s in shape[h])) - set(pick))
        pick.append(rng.choice(pool))
    (out / f"M-{posid}-seed{seed}.txt").write_text("".join(h + "\n" for h in pick))
print(posid, "matched shapes", {h: sorted(shape[h]) for h in S},
      "pool sizes", {h: len(set().union(*(by_shape.get(s, set()) for s in shape[h]))) for h in S})
