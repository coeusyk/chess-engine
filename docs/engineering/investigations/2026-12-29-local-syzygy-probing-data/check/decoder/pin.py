import random, chess
rng = random.Random(8086)
n = dict(KRPvKP=0, KBPvKP=0)
for name, extra in (("KRPvKP", chess.ROOK), ("KBPvKP", chess.BISHOP)):
    while n[name] < 300:
        f = rng.randrange(8)
        g = rng.choice([x for x in (f - 1, f + 1) if 0 <= x < 8])
        their, mine = chess.square(f, 4), chess.square(g, 4)
        behind, frm = chess.square(f, 5), chess.square(f, 6)
        wk = chess.square(rng.randrange(8), 4) if extra == chess.ROOK and rng.random() < 0.8 else rng.randrange(64)
        bk, x = rng.randrange(64), rng.randrange(64)
        if len({their, mine, wk, bk, x}) < 5 or {wk, bk, x} & {behind, frm}:
            continue
        b = chess.Board(None)
        b.set_piece_at(their, chess.Piece(chess.PAWN, False))
        b.set_piece_at(mine, chess.Piece(chess.PAWN, True))
        b.set_piece_at(wk, chess.Piece(chess.KING, True))
        b.set_piece_at(bk, chess.Piece(chess.KING, False))
        b.set_piece_at(x, chess.Piece(extra, False))
        b.turn = True
        b.ep_square = behind
        if not b.is_valid() or not b.has_pseudo_legal_en_passant() or b.has_legal_en_passant():
            continue
        n[name] += 1
        for y in (b, b.mirror()):
            print(y.fen(en_passant="fen") + "|pin|" + name)
