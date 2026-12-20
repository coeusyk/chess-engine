"""Draw 2,000 legal bare-king positions per ending with a fixed seed, White (the attacker) to move.

Same rules as the simple mates of the qualification (step1.py, simple_positions): a valid position that is not over,
two bishops on opposite colours, and Black could not capture a piece at once if it were Black's turn.
Writes positions.tsv: id, ending, fen.

Usage: python positions.py
"""
import random

import chess

SEED, PER = 20261219, 2000
ENDINGS = {"KQK": "Q", "KRK": "R", "KBBK": "BB", "KBNK": "BN"}


def draw(rng, pieces):
    board = chess.Board(None)
    squares = rng.sample(range(64), 2 + len(pieces))
    board.set_piece_at(squares[0], chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(squares[1], chess.Piece(chess.KING, chess.BLACK))
    for sq, sym in zip(squares[2:], pieces):
        board.set_piece_at(sq, chess.Piece.from_symbol(sym))
    board.turn = chess.WHITE
    if not board.is_valid() or board.is_game_over():
        return None
    if pieces == "BB" and len({(chess.square_file(s) + chess.square_rank(s)) & 1
                               for s in board.pieces(chess.BISHOP, chess.WHITE)}) < 2:
        return None
    flipped = board.copy()
    flipped.turn = chess.BLACK
    if not flipped.is_valid() or any(flipped.is_capture(m) for m in flipped.legal_moves):
        return None
    return board.fen()


def main():
    rng = random.Random(SEED)
    with open("positions.tsv", "w", encoding="utf-8") as out:
        for ending, pieces in ENDINGS.items():
            made = 0
            while made < PER:
                fen = draw(rng, pieces)
                if fen:
                    out.write(f"{ending}-{made}\t{ending}\t{fen}\n")
                    made += 1


if __name__ == "__main__":
    main()
