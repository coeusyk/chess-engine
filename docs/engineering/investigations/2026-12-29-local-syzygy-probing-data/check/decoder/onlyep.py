import chess
out = []
for f in range(8):
    for g in (f - 1, f + 1):
        if not 0 <= g < 8:
            continue
        for wk in range(64):
            for bk in range(64):
                their, mine = chess.square(f, 4), chess.square(g, 4)
                behind, frm = chess.square(f, 5), chess.square(f, 6)
                if len({their, mine, wk, bk}) < 4 or wk in (behind, frm) or bk in (behind, frm):
                    continue
                b = chess.Board(None)
                b.set_piece_at(their, chess.Piece(chess.PAWN, False))
                b.set_piece_at(mine, chess.Piece(chess.PAWN, True))
                b.set_piece_at(wk, chess.Piece(chess.KING, True))
                b.set_piece_at(bk, chess.Piece(chess.KING, False))
                b.turn = True
                b.ep_square = behind
                if not b.is_valid() or not b.has_legal_en_passant():
                    continue
                ms = list(b.legal_moves)
                if all(b.is_en_passant(m) for m in ms):
                    for x in (b, b.mirror()):
                        out.append(x.fen(en_passant="fen") + "|onlyep|KPvKP|" + ("check" if b.is_check() else "nocheck"))
print("\n".join(out))
