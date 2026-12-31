"""ordinary.py OUT JAR [every] : (with every, any difference fails) 200 ordinary positions and 10 sequences with the table kept, one build against alt, both networks. The engines of a pair differ
only where a search reached rook and bishop against rook, so a difference has to come from a position that still has what the class needs."""
import json
import sys

import chess

import equal
import rook

one, seq = equal.positions()


def can_reach(fen):
    """Both sides still have a rook and one of them a bishop, or can get one by a promotion."""
    b = chess.Board(fen)
    has = lambda t, c: bool(b.pieces(t, c)) or bool(b.pawns & b.occupied_co[c])  # noqa: E731
    return all(has(chess.ROOK, c) for c in (True, False)) and any(has(chess.BISHOP, c) for c in (True, False))


bad, lines = 0, []
for name, net in (("net", True), ("h512", rook.H512)):
    x, y = (equal.searches(j, net, one, []) for j in ("alt", sys.argv[2]))
    d = [f for f, p, q in zip(one, x, y) if p != q]
    bad += sum(not can_reach(f) for f in d)
    moves = sum(p["move"] != q["move"] for p, q in zip(x, y))
    s, t = (equal.searches(j, net, [], seq) for j in ("alt", sys.argv[2]))
    lines.append(json.dumps({"net": name, "positions": len(one), "cannot reach the class": sum(not can_reach(f) for f in one), "different": len(d), "different although they cannot reach it": bad,
                             "other move": moves, "searches in sequences": len(s), "different in sequences": sum(p != q for p, q in zip(s, t)) + abs(len(s) - len(t))}))
open(sys.argv[1], "w").write("\n".join(lines) + "\n")
sys.exit(1 if bad or (len(sys.argv) > 3 and any(json.loads(l)['different'] or json.loads(l)['different in sequences'] for l in lines)) else 0)
