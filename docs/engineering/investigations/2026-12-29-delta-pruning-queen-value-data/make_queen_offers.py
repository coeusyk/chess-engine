#!/usr/bin/env python3
"""Seeded random positions in which the side to move can offer a queen trade (python-chess).

  make_queen_offers.py OUT.fen [--count 3000] [--seed 21]

The playouts avoid moves that hang material. A position is kept when a quiet queen move exists that the enemy queen can
answer by capture and that can be recaptured. DeltaCounts "children" then takes the queen captures of these positions.
"""
import argparse
import random

import chess


def playout(rng):
    board = chess.Board()
    for _ in range(rng.randint(6, 40)):
        moves = list(board.legal_moves)
        if not moves:
            break
        weights = []
        for move in moves:
            piece = board.piece_type_at(move.from_square)
            weight = 1.0
            if piece == chess.QUEEN:
                weight = 2.5
            if piece in (chess.KNIGHT, chess.BISHOP):
                weight = 2.0
            if piece == chess.PAWN:
                weight = 1.5
            if piece == chess.KING:
                weight = 0.2
            if board.is_capture(move):
                weight *= 1.5
            if board.is_attacked_by(not board.turn, move.to_square) and not board.is_capture(move):
                weight *= 0.15
            weights.append(weight)
        board.push(rng.choices(moves, weights)[0])
    return board


def offers_a_trade(board):
    for move in board.legal_moves:
        if board.piece_type_at(move.from_square) != chess.QUEEN or board.is_capture(move):
            continue
        board.push(move)
        replies = [r for r in board.legal_moves
                   if r.to_square == move.to_square and board.piece_type_at(r.from_square) == chess.QUEEN]
        recaptured = False
        if replies:
            board.push(replies[0])
            recaptured = any(x.to_square == move.to_square for x in board.legal_moves)
            board.pop()
        board.pop()
        if recaptured:
            return True
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--count", type=int, default=3000)
    p.add_argument("--seed", type=int, default=21)
    a = p.parse_args()
    rng = random.Random(a.seed)
    out = []
    while len(out) < a.count:
        board = playout(rng)
        if (board.is_game_over() or not board.pieces(chess.QUEEN, True) or not board.pieces(chess.QUEEN, False)
                or board.is_check()):
            continue
        if offers_a_trade(board):
            out.append(board.fen())
    with open(a.out, "w") as f:
        f.write("".join(x + "\n" for x in out))
    print(len(out))


if __name__ == "__main__":
    main()
