"""Held-out positions of rule R: python3 -I select.py RUNDIR > held.tsv (evaluator, screen index, known mate, fen)."""
import glob
import sys

PARITY = int(sys.argv[2]) if len(sys.argv) > 2 else 1
screen, known = {}, {}
for f in glob.glob(sys.argv[1] + "/**/screen-*.tsv", recursive=True):
    for line in open(f):
        c = line.rstrip("\n").split("\t")
        screen.setdefault((c[0], c[1]), {})[int(c[2])] = int(c[7]) if c[7] else 6_000_000
        known[int(c[2])] = c[4]
for ev in ("classical", "nnue"):
    base = screen[("base", ev)]
    hits = [i for i in sorted(base) if i % 2 == PARITY and any(
        screen[(v, ev)][i] >= 4 * base[i] and min(screen[(v, ev)][i], base[i]) >= 20_000
        for v in ("t1", "t2", "t3", "t4", "nt", "lq", "ntall"))]
    take = hits if len(hits) <= 40 else [hits[j * len(hits) // 40] for j in range(40)]
    print(f"{ev}: {len(hits)} positions of this half qualify, {len(take)} taken", file=sys.stderr)
    for i in take:
        print(ev, i, known[i], sep="\t")
