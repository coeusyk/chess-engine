"""Step 9 of RULES.md: the independent positions and the mate positions, chosen from labels only (no Vex score is read).
Usage: pick9.py <stage1.csv> <labels.tsv> <outdir>
Writes pool.tsv (more than needed, in order of choice) and mates.tsv. Columns: fen, white cp or mate, source row."""
import csv
import hashlib
import sys

SRC, LAB, OUT = sys.argv[1:4]
SALT = "king-pressure-20261217 "
POOL, MATES = 75_000, 3_000


def key(fen):
    return " ".join(fen.split()[:2])


def mirror(fen):
    b, s = fen.split()[:2]
    return "/".join(reversed(b.split("/"))).swapcase() + " " + ("b" if s == "w" else "w")


def pawns(fen):
    return "".join(c if c in "pP/" else "." * (int(c) if c.isdigit() else 1) for c in fen.split()[0])


seen = {key(l.split("\t")[0]) for l in open(LAB).read().splitlines()[1:]}
best = {"cp": {}, "mate": {}}
for row, (fen, cp, mate) in enumerate(csv.reader(open(SRC))):
    if mate:
        kind, value = "mate", int(mate)
        if not 2 <= value <= 6:
            continue
    else:
        kind, value = "cp", int(cp)
        if abs(value) > 1000:
            continue
    if key(fen) in seen or mirror(fen) in seen:
        continue
    h = hashlib.sha256((SALT + fen).encode()).hexdigest()
    p = pawns(fen)
    if p not in best[kind] or h < best[kind][p][0]:
        best[kind][p] = (h, fen, value * (1 if fen.split()[1] == "w" else -1), row)
for kind, name, count in (("cp", "pool.tsv", POOL), ("mate", "mates.tsv", MATES)):
    chosen = sorted(best[kind].values())[:count]
    assert len(chosen) == count, (kind, len(chosen))
    with open(f"{OUT}/{name}", "w") as f:
        f.writelines(f"{fen} 0 1\t{v}\t{row}\n" for _, fen, v, row in chosen)
    print(name, "pawn structures available", len(best[kind]), "chosen", count)
