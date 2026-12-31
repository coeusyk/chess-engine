"""verdict_games.py : the paired games against Stockfish read again. How each ended, the least favourable reading, the games that went against the change. No engine."""
import json
from collections import Counter
from math import comb

import chess

import lab

local = lab.Local()
load = lambda f: {r["fen"]: r for r in map(json.loads, open(f"rc/{f}.jsonl"))}  # noqa: E731


def end(r):
    b = chess.Board(r["fen"])
    for m in r["moves"]:
        b.push_uci(m)
    why = "lost" if r["result"] != "held" else "stalemate" if b.is_stalemate() else "bare kings or minor piece" if b.is_insufficient_material() else "repetition" if b.is_repetition(3) else \
        "fifty moves" if b.is_fifty_moves() else "drawn with fewer men" if len(b.piece_map()) < 5 else "cap of 40 moves"
    if r["result"] == "held" and why not in ("stalemate", "bare kings or minor piece", "repetition", "fifty moves"):
        assert local.probe(b)[0] not in ("loss" if b.turn == chess.Board(r["fen"]).turn else "win",), (r["fen"], local.probe(b))
    return why, b


def sign(x, y):
    n, k = x + y, min(x, y)
    return min(1, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1


for title, a, b in (("inside, Empyrean I", "sf-hold-root2-net", "sf-hold-alt-net"), ("inside, h512_s8_a", "sf-hold-root2-h512", "sf-hold-alt-h512"), ("entering, Empyrean I", "sf-enter-root2-net", "sf-enter-alt-net")):
    x, y = load(a), load(b)
    ex, ey = ({f: end(r) for f, r in g.items()} for g in (x, y))
    print(f"== {title}\n  change {dict(Counter(e[0] for e in ex.values()))}\n  #641   {dict(Counter(e[0] for e in ey.values()))}")
    for name, hx, hy in (("as played", lambda f: x[f]["result"] == "held", lambda f: y[f]["result"] == "held"),
                         ("cap counts as lost for both", lambda f: ex[f][0] not in ("lost", "cap of 40 moves"), lambda f: ey[f][0] not in ("lost", "cap of 40 moves")),
                         ("cap lost for the change, held for #641", lambda f: ex[f][0] not in ("lost", "cap of 40 moves"), lambda f: ey[f][0] != "lost")):
        up, down = sum(hx(f) and not hy(f) for f in x), sum(hy(f) and not hx(f) for f in x)
        print(f"  {name:40} {sum(map(hx, x))} and {sum(map(hy, x))} of {len(x)}, +{up} -{down}, p {sign(up, down):.5f}")
    d = [next((i for i, (p, q) in enumerate(zip(x[f]["moves"], y[f]["moves"])) if p != q), None) for f in x]
    print("  first different half-move, median", sorted(i for i in d if i is not None)[len([i for i in d if i is not None]) // 2], "| identical games", sum(i is None for i in d))
    for f in x:
        if x[f]["result"] != "held" and y[f]["result"] == "held":
            print("  against the change:", f, "lost after", len(x[f]["moves"]), "half-moves, last", x[f]["moves"][-1], "; #641 held by", ey[f][0])
A, B = {tuple(r["fen"].split()[:2]) for r in load("sf-hold-root2-net").values()}, {tuple(r["fen"].split()[:2]) for r in map(json.loads, open("rc/sets/defence-221.jsonl"))}
print("starts of the games that are also in the primary set:", len(A & B))

# How often does a move of Vex lose the draw, and what would the capped games add until the fifty-move rule ends them?
for title, names in (("change", ("sf-hold-root2-net", "sf-hold-root2-h512", "sf-enter-root2-net")), ("#641", ("sf-hold-alt-net", "sf-hold-alt-h512", "sf-enter-alt-net"))):
    for n in names:
        g = load(n)
        moves = sum((len(r["moves"]) + 1) // 2 for r in g.values())
        lost = sum(r["result"] != "held" for r in g.values())
        left = [max(0, (100 - b.halfmove_clock) // 2) for why, b in map(end, g.values()) if why == "cap of 40 moves"]
        print(f"{title:7} {n:20} losses {lost} in {moves} moves = {100 * lost / moves:.2f} per 100 | capped {len(left)}, moves left {sum(left)}, expected further losses {lost / moves * sum(left):.1f}")
