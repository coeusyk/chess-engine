#!/usr/bin/env python3
"""A seeded sample of game positions from an EPD file of the repository.

  sample_positions.py data/quiet-labeled-augmented.epd OUT.fen [--count 1000] [--seed 20261229] [--both-queens]

Kept are legal positions with a move to play, each placement once, and with --both-queens only those in which each side
still has a queen.
"""
import argparse
import random

import chess


def main():
    p = argparse.ArgumentParser()
    p.add_argument("epd")
    p.add_argument("out")
    p.add_argument("--count", type=int, default=1000)
    p.add_argument("--seed", type=int, default=20261229)
    p.add_argument("--both-queens", action="store_true")
    a = p.parse_args()
    with open(a.epd) as f:
        lines = f.read().splitlines()
    random.Random(a.seed).shuffle(lines)
    out, seen = [], set()
    for line in lines:
        fields = line.split()
        if len(fields) < 4:
            continue
        try:
            board = chess.Board(" ".join(fields[:4]) + " 0 1")
        except ValueError:
            continue
        if not board.is_valid() or board.is_game_over() or board.board_fen() in seen:
            continue
        if a.both_queens and not (board.pieces(chess.QUEEN, chess.WHITE) and board.pieces(chess.QUEEN, chess.BLACK)):
            continue
        seen.add(board.board_fen())
        out.append(board.fen())
        if len(out) == a.count:
            break
    with open(a.out, "w") as f:
        f.write("".join(x + "\n" for x in out))
    print(len(out), "positions")


if __name__ == "__main__":
    main()
