import random, chess
rng = random.Random(7)
found = []
tries = 0
while len(found) < 6 and tries < 3000000:
    tries += 1
    black_pawn = chess.square(rng.randrange(8), 3)
    f = chess.square_file(black_pawn) + rng.choice([-1, 1])
    if not 0 <= f < 8: continue
    white_pawn = chess.square(f, 3)
    wk, wr, bk = rng.sample(range(64), 3)
    if len({black_pawn, white_pawn, wk, wr, bk}) != 5: continue
    b = chess.Board(None)
    for sq, p in ((white_pawn, 'P'), (black_pawn, 'p'), (wk, 'K'), (wr, 'R'), (bk, 'k')):
        b.set_piece_at(sq, chess.Piece.from_symbol(p))
    b.turn = chess.BLACK
    ep = white_pawn - 8
    if b.piece_at(ep) or b.piece_at(ep - 8): continue
    b.ep_square = ep
    if not b.is_valid() or b.is_check(): continue
    moves = list(b.legal_moves)
    if moves and all(b.is_en_passant(m) for m in moves):
        found.append(b.fen())
print(tries, *found, sep='\n')
