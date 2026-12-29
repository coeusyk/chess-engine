"""Mates in two at clock 99: the first move has to reset the count (a capture or a pawn move on the hundredth half move).

Arguments: scratch folder, develop jar, candidate jar, positions wanted.
"""
import collections
import random
import sys

import chess

from fmr_fuzz import memo, position, wins
from uci import Engine

out, dev, cand, wanted = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
rng = random.Random(17)
engines = {(b, e): Engine(j, e) for b, j in (("dev", dev), ("cand", cand)) for e in ("classical", "nnue")}
stats = collections.Counter()
while stats["positions"] < wanted:
    parts = position(rng).split()
    parts[4] = "99"
    fen = " ".join(parts)
    memo.clear()
    if wins(chess.Board(fen), 1) or not wins(chess.Board(fen), 3):
        continue
    stats["positions"] += 1
    for key, engine in engines.items():
        best, score, _, _ = engine.search("position fen " + fen, "go depth 8")
        if not score or score[0] != "mate" or score[1] != 2:
            stats[key + ("no mate 2 announced",)] += 1
            continue
        b = chess.Board(fen)
        b.push_uci(best)
        if b.halfmove_clock != 0:
            stats[key + ("move does not reset",)] += 1
for engine in engines.values():
    engine.close()
for k, v in sorted(stats.items(), key=str):
    print(k, v)
