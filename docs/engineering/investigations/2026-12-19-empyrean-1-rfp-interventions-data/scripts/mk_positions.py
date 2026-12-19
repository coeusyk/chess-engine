"""Positions of slices B2 and B3: rows 1,001 to 1,500 of mates.tsv (read by line number, the held-out rows are never
opened past line 1,500) and the 2,000 parity positions.

Usage: python mk_positions.py MATES_TSV PAR_FENS OUT_TSV
Writes OUT_TSV with a header line and the columns set (mates or par), index (the mates.tsv line number, or the line
number in par.fens), fen.
"""
import sys
from itertools import islice

mates, par, out = sys.argv[1:4]
with open(out, "w") as f:
    f.write("set\tindex\tfen\n")
    with open(mates) as m:
        for n, line in enumerate(islice(m, 1500), start=1):
            if n >= 1001:
                f.write(f"mates\t{n}\t{line.split(chr(9))[0]}\n")
    for n, line in enumerate(open(par), start=1):
        f.write(f"par\t{n}\t{line.strip()}\n")
