#!/usr/bin/env python3
"""Stockfish's view of the root moves that differ between two "moves" tables (python-chess).

  judge.py STOCKFISH FIRST.tsv SECOND.tsv OUT.tsv [--depth 16] [--margin 30]

Each move is searched on its own at a fixed depth, with one thread and a cleared 64 MB table. A move is better when its
score is higher by at least the margin.
"""
import argparse

import chess
import chess.engine


def table(path):
    with open(path) as f:
        rows = [line.rstrip("\n").split("\t") for line in f.read().splitlines()[1:]]
    return {r[0]: r[1] for r in rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stockfish")
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("out")
    p.add_argument("--depth", type=int, default=16)
    p.add_argument("--margin", type=int, default=30)
    a = p.parse_args()
    first, second = table(a.first), table(a.second)
    changed = [fen for fen in first if first[fen] != second[fen]]
    counts = {"first": 0, "second": 0, "within": 0}
    engine = chess.engine.SimpleEngine.popen_uci(a.stockfish)
    try:
        engine.configure({"Threads": 1, "Hash": 64})
        with open(a.out, "w") as out:
            out.write("fen\tfirst\tfirst_cp\tsecond\tsecond_cp\tbetter\n")
            for fen in changed:
                board = chess.Board(fen)
                scores = []
                for move in (first[fen], second[fen]):
                    info = engine.analyse(board, chess.engine.Limit(depth=a.depth),
                                          root_moves=[chess.Move.from_uci(move)], game=object())
                    scores.append(info["score"].pov(board.turn).score(mate_score=100000))
                gap = scores[1] - scores[0]
                better = "second" if gap >= a.margin else "first" if gap <= -a.margin else "within"
                counts[better] += 1
                out.write("\t".join([fen, first[fen], str(scores[0]), second[fen], str(scores[1]), better]) + "\n")
    finally:
        engine.quit()
    print("changed %d: first better %d, second better %d, within %d cp %d"
          % (len(changed), counts["first"], counts["second"], a.margin, counts["within"]))


if __name__ == "__main__":
    main()
