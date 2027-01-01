# find KQPvK positions with mate in 2 (none in 1), and a king shuffle that repeats the root
import chess, random
rng = random.Random(5)
def mate1(b):
    for m in b.legal_moves:
        b.push(m); c = b.is_checkmate(); b.pop()
        if c: return True
    return False
def mate2(b):
    for m in b.legal_moves:
        b.push(m)
        ok = not b.is_stalemate() and b.legal_moves.count() > 0 and all((b.push(r), mate1(b), b.pop())[1] for r in list(b.legal_moves))
        b.pop()
        if ok: return m
    return None
n = 0
while n < 3:
    b = chess.Board(None)
    sq = rng.sample(range(64), 4)
    if chess.square_rank(sq[2]) not in (1, 2, 3): continue
    for s, p in zip(sq, 'KQPk'): b.set_piece_at(s, chess.Piece.from_symbol(p))
    if not b.is_valid() or mate1(b): continue
    m = mate2(b)
    if m is None or b.piece_type_at(m.from_square) == chess.PAWN: continue
    # shuffle: white king out and back, black king out and back
    found = None
    for w1 in [x for x in b.legal_moves if b.piece_type_at(x.from_square) == chess.KING]:
        c = b.copy(); c.push(w1)
        for k1 in list(c.legal_moves):
            d = c.copy(); d.push(k1)
            w2 = chess.Move(w1.to_square, w1.from_square); k2 = chess.Move(k1.to_square, k1.from_square)
            if w2 in d.legal_moves:
                d.push(w2)
                if k2 in d.legal_moves:
                    d.push(k2)
                    if d.board_fen() == b.board_fen(): found = [w1, k1, w2, k2]; break
        if found: break
    if not found: continue
    if not any(b.piece_type_at(x.from_square) == chess.PAWN for x in b.legal_moves): continue
    n += 1
    print(b.fen(), '|', ' '.join(x.uci() for x in found), '|', m.uci())
