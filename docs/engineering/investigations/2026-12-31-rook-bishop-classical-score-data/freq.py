"""freq.py PGN... : how often recorded games reach rook and bishop against rook, and what happens there. No engine runs, exact tables judge.

For each match: games, games that reach the class, games with a decided or drawn first position in it, results given away inside it by the side to move,
and the decisions one step before: the side to move has a capture (or promotion) into the class, split by whether it was the only move that kept the result."""
import json
import sys
from collections import Counter

import chess
import chess.pgn

import lab

wdl = lab.Local().tb.probe_wdl
clip = lambda v: 0 if abs(v) < 2 else v  # noqa: E731


def in_class(b):
    return not b.pawns and chess.popcount(b.occupied) == 5 and chess.popcount(b.bishops) == 1 and all(
        chess.popcount(b.rooks & b.occupied_co[c]) == 1 for c in (True, False))


for path in sys.argv[1:]:
    n = Counter()
    with open(path, errors="replace") as f:
        while (g := chess.pgn.read_game(f)) is not None:
            n["games"] += 1
            b, seen = g.board(), False
            n["with errors"] += bool(g.errors)
            for m in g.mainline_moves():
                n["plies"] += 1
                if 5 <= chess.popcount(b.occupied) <= 6:
                    if in_class(b):
                        v = clip(wdl(b))
                        if not seen:
                            n["reach the class"] += 1
                            n["first position " + ("drawn" if v == 0 else "decided")] += 1
                            seen = True
                        n["moves inside"] += 1
                        b.push(m)
                        after = 2 if b.is_checkmate() else 0 if b.is_stalemate() or b.is_insufficient_material() else -clip(wdl(b))
                        b.pop()
                        if after < v:
                            n["results given away inside"] += 1
                    elif chess.popcount(b.occupied) == 6 and chess.popcount(b.rooks) == 2 and chess.popcount(b.bishops) >= 1:
                        into = []
                        for x in b.legal_moves:
                            if b.is_capture(x):
                                b.push(x)
                                if in_class(b):
                                    into.append((x, -clip(wdl(b))))
                                b.pop()
                        if into:
                            n["positions with a capture into the class"] += 1
                            n["  taken"] += any(m == x for x, _ in into)
                            lone = chess.popcount(b.occupied_co[b.turn]) == 2
                            n["  lone rook to move, the capture draws"] += lone and any(v == 0 for _, v in into)
                            n["  lone rook to move, the capture draws, not taken"] += lone and any(v == 0 for _, v in into) and not any(m == x for x, _ in into)
                b.push(m)
            n["end with 6 men or fewer"] += chess.popcount(b.occupied) <= 6
            n["end with 10 men or fewer"] += chess.popcount(b.occupied) <= 10
            if b.occupied and in_class(b) and not seen:
                n["reach the class"] += 1
                n["reached by the last move"] += 1
    print(json.dumps({"match": "/".join(path.split("vex-bench/")[-1].split("/")[:2]), **n}), flush=True)
