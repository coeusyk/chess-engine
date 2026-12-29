import chess, sys
V = {chess.PAWN:100, chess.KNIGHT:320, chess.BISHOP:330, chess.ROOK:500, chess.QUEEN:900, chess.KING:20000}
def eng_index(sq):  # engine a8=0
    return (7 - chess.square_rank(sq)) * 8 + chess.square_file(sq)
def recaptures(b, t):
    out = []
    for m in b.legal_moves:
        if m.to_square != t or not b.is_capture(m) or b.is_en_passant(m):
            continue
        if m.promotion and m.promotion != chess.QUEEN:
            continue
        out.append(m)
    return out
def gain(b, m):
    g = V[b.piece_type_at(m.to_square)] if not b.is_en_passant(m) else 100
    if m.promotion: g += V[m.promotion] - 100
    return g
def rule(b, t):
    ms = recaptures(b, t)
    if not ms: return 0
    m = min(ms, key=lambda m: (V[b.piece_type_at(m.from_square)], eng_index(m.from_square)))
    g = gain(b, m); b.push(m); r = rule(b, t); b.pop()
    return max(0, g - r)
def minimax(b, t):   # any attacker, or stand pat
    best = 0
    for m in recaptures(b, t):
        g = gain(b, m); b.push(m); r = minimax(b, t); b.pop()
        best = max(best, g - r)
    return best
def see(b, m, f):
    g = gain(b, m); b.push(m); r = f(b, m.to_square); b.pop()
    return g - r
if __name__ == '__main__':
    fen = sys.argv[1]
    for f in (fen, chess.Board(fen).mirror().fen()):
        b = chess.Board(f)
        for u in sys.argv[2:]:
            mv = chess.Move.from_uci(u)
            if f != fen:
                mv = chess.Move(chess.square_mirror(mv.from_square), chess.square_mirror(mv.to_square), mv.promotion)
            print(f, mv, 'documented-rule', see(b, mv, rule), 'full-minimax', see(b, mv, minimax))
