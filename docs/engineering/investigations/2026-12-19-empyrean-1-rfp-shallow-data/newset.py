"""The new independent mate positions of revision 5, slice S, drawn by pick9.py's own rule.

    python -I newset.py STAGE1.csv LABELS.tsv MATES.tsv POOL.tsv PAR.fens PAR_FLIP.fens REGISTERED.jsonl OUT.tsv

pick9.py (2026-12-17-king-pressure-evidence-data) keeps, for each pawn structure, the mate in 2 to 6 with the lowest
salted SHA-256 and writes the first 3,000 of those in hash order as mates.tsv. This script repeats that ordering
unchanged, checks that its first 3,000 entries equal mates.tsv byte for byte, and writes entries 3,001 to 4,500 in the
same format. Every new entry has a pawn structure that no mates.tsv row has, by construction. It then checks that no
new FEN (board and side to move) appears in mates.tsv, pool.tsv, the parity positions or their flips, or the
registered tactical positions, and prints the counts.
"""
import csv
import hashlib
import json
import sys

SRC, LAB, MATES, POOL, PAR, PAR_FLIP, REG, OUT = sys.argv[1:9]
SALT = "king-pressure-20261217 "
FIRST, EXTRA = 3_000, 1_500


def key(fen):
    return " ".join(fen.split()[:2])


def mirror(fen):
    b, s = fen.split()[:2]
    return "/".join(reversed(b.split("/"))).swapcase() + " " + ("b" if s == "w" else "w")


def pawns(fen):
    return "".join(c if c in "pP/" else "." * (int(c) if c.isdigit() else 1) for c in fen.split()[0])


seen = {key(l.split("\t")[0]) for l in open(LAB).read().splitlines()[1:]}
best = {}
for row, (fen, cp, mate) in enumerate(csv.reader(open(SRC))):
    if not mate:
        continue
    value = int(mate)
    if not 2 <= value <= 6:
        continue
    if key(fen) in seen or mirror(fen) in seen:
        continue
    h = hashlib.sha256((SALT + fen).encode()).hexdigest()
    p = pawns(fen)
    if p not in best or h < best[p][0]:
        best[p] = (h, fen, value * (1 if fen.split()[1] == "w" else -1), row)

ordered = sorted(best.values())
print("mate pawn structures available", len(ordered))
lines = [f"{fen} 0 1\t{v}\t{row}\n" for _, fen, v, row in ordered[:FIRST + EXTRA]]
assert len(lines) == FIRST + EXTRA, len(lines)
assert "".join(lines[:FIRST]) == open(MATES).read(), "the first 3,000 entries do not reproduce mates.tsv"
print("first 3,000 entries equal mates.tsv byte for byte")
new = lines[FIRST:]
with open(OUT, "w") as f:
    f.writelines(new)

new_keys = {key(l.split("\t")[0]) for l in new}
others = {
    "mates.tsv": {key(l.split("\t")[0]) for l in open(MATES)},
    "pool.tsv": {key(l.split("\t")[0]) for l in open(POOL)},
    "parity positions": {key(l) for l in open(PAR) if l.strip()},
    "parity flips": {key(l) for l in open(PAR_FLIP) if l.strip()},
    "registered tactical positions": {key(json.loads(l)["fen"]) for l in open(REG)},
}
for name, keys in others.items():
    print(f"new positions also in {name}: {len(new_keys & keys)}")
used_structures = {pawns(l.split("\t")[0]) for l in lines[:FIRST]}
print("new positions sharing a pawn structure with mates.tsv:",
      sum(pawns(l.split("\t")[0]) in used_structures for l in new))
print("new positions", len(new), "distinct", len(new_keys), "source rows", min(int(l.split("\t")[2]) for l in new), "to",
      max(int(l.split("\t")[2]) for l in new))
