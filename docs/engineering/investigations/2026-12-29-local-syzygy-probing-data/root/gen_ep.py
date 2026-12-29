# Positions with a legal en passant capture at the root, from the tables with pawns on both sides.
import random
import sys

import chess

rng = random.Random(int(sys.argv[1]))
rows = []
while len(rows) < int(sys.argv[2]):
    board = chess.Board(None)
    us = rng.random() < 0.5
    board.turn = us
    f = rng.randrange(8)
    g = f + rng.choice([-1, 1])
    if not 0 <= g < 8:
        continue
    theirs = chess.square(f, 3 if not us == chess.WHITE else 4)
    ours = chess.square(g, chess.square_rank(theirs))
    back = theirs + 8 if us == chess.WHITE else theirs - 8
    start = theirs + 16 if us == chess.WHITE else theirs - 16
    free = [s for s in range(64) if s not in (theirs, ours, back, start)]
    wk, bk = rng.sample(free, 2)
    board.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(ours, chess.Piece(chess.PAWN, us))
    board.set_piece_at(theirs, chess.Piece(chess.PAWN, not us))
    board.ep_square = back
    board.halfmove_clock = 0
    if board.is_valid() and board.has_legal_en_passant() and not board.is_game_over():
        rows.append(board.fen(en_passant='legal'))
print('\n'.join(rows))
