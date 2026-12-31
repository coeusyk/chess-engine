"""equal.py JAR_A JAR_B [--bare] : do two builds search identically? Move, score, depth and node count of every search.

200 positions from an empty table and 10 sequences of 20 moves with the table kept, for both evaluators, 500,000 nodes.
With --bare: 100 bare-king positions from an empty table, Classical (the network path is the same there). JAR may carry flags: tt:-Ddiag.fix=true,...
"""
import json
import random
import sys

import chess

import lab

NODES = 500_000


def positions():
    rng = random.Random(77)
    rows = [l.split("\t") for l in (lab.RUN / "mates.tsv").read_text().splitlines()]
    fens = sorted({f for r in rows for f in r if f.count("/") == 7})
    corpus = {r["fen"] for r in lab.ea.load(lab.RUN / "repo/tools/endgame-positions.csv")[0]}
    ordinary = [f for f in fens if f not in corpus and not bare(chess.Board(f)) and not chess.Board(f).is_game_over()]
    small = lab.positions("kqkr", 30, 78, 10) + lab.positions("kqkp", 30, 78, 6)
    openings = [" ".join(l.split()[:4]) + " 0 1" for l in (lab.RUN / "noob_3moves.epd").read_text().splitlines()]
    return rng.sample(ordinary, 140) + small, rng.sample(openings, 10)


def bare(b):
    return not b.pawns and 1 in (len(b.pieces(t, c)) for t in (6,) for c in (True,) if chess.popcount(b.occupied_co[c]) == 1) or \
        not b.pawns and chess.popcount(b.occupied_co[False]) == 1


def engine(spec, net):
    jar, _, flags = spec.partition(":")
    return lab.engine(jar, "", net, flags.split(",") if flags else ())


def searches(spec, net, single, sequences):
    out = []
    with engine(spec, net) as vex:
        for fen in single:
            vex.uci.send("ucinewgame")
            out.append(vex.search(fen, [], NODES))
        for fen in sequences:
            vex.uci.send("ucinewgame")
            moves, board = [], chess.Board(fen)
            for _ in range(20):
                if board.is_game_over(claim_draw=True):
                    break
                out.append(vex.search(fen, moves, NODES))
                board.push_uci(out[-1]["move"])
                moves.append(out[-1]["move"])
    return [{k: s[k] for k in ("move", "score_kind", "score", "depth", "nodes")} for s in out]


if __name__ == "__main__":
    a, b = sys.argv[1:3]
    if "--bare" in sys.argv:
        single = sum((lab.positions(k, 25, 79, m) for k, m in (("kbbk", 10), ("kbnk", 20), ("kqk", 6), ("krk", 10))), [])
        jobs = [(False, single, [])]
    else:
        single, seq = positions()
        jobs = [(net, single, seq) for net in (False, True)]
    for net, one, many in jobs:
        x, y = searches(a, net, one, many), searches(b, net, one, many)
        print(json.dumps({"a": a, "b": b, "net": net, "bare": "--bare" in sys.argv, "searches": len(x), "positions": len(one),
                          "sequences": len(many), "different": sum(p != q for p, q in zip(x, y)) + abs(len(x) - len(y)), "nodes": sum(s["nodes"] or 0 for s in x)}), flush=True)
