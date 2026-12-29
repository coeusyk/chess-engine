import chess, functools
def mates(b, plies):
    # side to move can force mate within `plies` half-moves (odd)
    for m in b.legal_moves:
        b.push(m)
        if b.is_checkmate(): b.pop(); return True
        ok=False
        if plies>1:
            replies=list(b.legal_moves)
            if replies:
                ok=True
                for r in replies:
                    b.push(r)
                    if not mates(b, plies-2): ok=False
                    b.pop()
                    if not ok: break
        b.pop()
        if ok: return True
    return False
