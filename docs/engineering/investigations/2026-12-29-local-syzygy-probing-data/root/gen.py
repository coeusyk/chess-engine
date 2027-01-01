# Seeded random root positions with random halfmove clocks from every table that has both its files.
# Usage: gen.py N SEED OUT DIR...   Writes one FEN per line. No python-chess probing, only legality.
import os
import random
import sys

import chess

n, seed, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
names = []
for d in sys.argv[4:]:
    files = set(os.listdir(d))
    for f in sorted(files):
        if f.endswith('.rtbw') and f[:-5] + '.rtbz' in files and os.path.getsize(os.path.join(d, f)) % 64 == 16 \
                and os.path.getsize(os.path.join(d, f[:-5] + '.rtbz')) % 64 == 16:
            names.append(f[:-5])
rng = random.Random(seed)
rows = []
while len(rows) < n:
    name = rng.choice(names)
    first, second = name.split('v')
    board = chess.Board(None)
    pieces = [(c, True) for c in first] + [(c, False) for c in second]
    squares = rng.sample(range(64), len(pieces))
    ok = True
    flip = rng.random() < 0.5
    for sq, (c, white) in zip(squares, pieces):
        if c == 'P' and not 8 <= sq < 56:
            ok = False
        colour = chess.WHITE if white != flip else chess.BLACK
        board.set_piece_at(sq, chess.Piece(chess.PIECE_SYMBOLS.index(c.lower()), colour))
    if not ok:
        continue
    board.turn = rng.random() < 0.5
    # A third of the clocks near the fifty-move boundary, where the ranks differ.
    r = rng.random()
    board.halfmove_clock = rng.randrange(0, 100) if r < 0.6 else rng.randrange(75, 100) if r < 0.93 else 0
    if not board.is_valid() or board.is_game_over():
        continue
    # En passant where a double push could just have happened.
    if 'P' in first and 'P' in second and rng.random() < 0.5:
        us, them = board.turn, not board.turn
        for sq in board.pieces(chess.PAWN, them):
            rank = chess.square_rank(sq)
            if rank == (3 if them == chess.WHITE else 4):
                back = sq - 8 if them == chess.WHITE else sq + 8
                start = sq - 16 if them == chess.WHITE else sq + 16
                if board.piece_at(back) is None and board.piece_at(start) is None:
                    board.ep_square = back
                    if board.has_legal_en_passant():
                        board.halfmove_clock = 0
                        break
                    board.ep_square = None
    rows.append((board.fen(en_passant='legal'), name))

with open(out, 'w') as f:
    for fen, name in rows:
        f.write(fen + '\n')
print(len(rows), 'positions from', len(names), 'tables,', sum(1 for fen, _ in rows if fen.split()[3] != '-'),
      'with en passant', file=sys.stderr)
