"""other_endings.py make : 200 random drawn positions with one saving, quiet move, defender (Black) to move, seed 211, in four other endings."""
import random

import chess

import lab
import rook

for name, symbols in (("krnkr", "KRNkr"), ("krpkr", "KRPkr"), ("krkb", "KRkb"), ("krkn", "KRkn")):
    local, rng, found = lab.Local(), random.Random(211), []
    while len(found) < 200:
        b = rook.place(rng, symbols)
        if not b or b.legal_moves.count() <= 6:
            continue
        keep = rook.saving(local, b)
        if keep and len(keep) == 1 and not b.is_capture(keep[0]):
            found.append(b.fen())
    (rook.HERE / f"{name}-211.txt").write_text("\n".join(found) + "\n")
    print(name, len(found), flush=True)
