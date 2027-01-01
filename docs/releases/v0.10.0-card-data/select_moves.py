"""Selects the 170 moves on the v0.10.0 release card from the recorded late quiet moves.

    python select_moves.py records-classical.csv.gz > moves.csv

The README beside this file names the records. All of them are sorted by search depth (8 and more first, as one group), then place
in the move order, then static score from high to low, with ties in the order of the file. The middle one of each of 170 equal
parts is taken. No move is chosen by hand, and the pruning rule plays no part in the choice.
"""
import gzip
import hashlib
import sys

RECORDS = "cd32912f9eb558c451e67cb2e81e855f348165fd9b0e1fa3dc99bc1ef7a32fbe"  # SHA-256 of the unpacked records
SAMPLE = 170

raw = gzip.open(sys.argv[1]).read()
if hashlib.sha256(raw).hexdigest() != RECORDS:
    sys.exit("these are not the records of the card")
moves = []
for row in raw.decode("ascii").split():
    f = row.split(",")
    # depth, place in the move order (1 is the first move), improving, static score minus alpha, expected node type (0 is PV)
    moves.append((int(f[1]), int(f[2]) + 1, int(f[4]), int(f[8]), int(f[9])))
moves.sort(key=lambda m: (-min(m[0], 8), m[1], -m[3]))
print("depth,place,improving,score_minus_alpha,node_type")
for i in range(SAMPLE):
    print(*moves[(2 * i + 1) * len(moves) // (2 * SAMPLE)], sep=",")
