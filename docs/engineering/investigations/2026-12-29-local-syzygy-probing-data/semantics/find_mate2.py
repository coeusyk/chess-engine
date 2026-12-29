import chess, chess.syzygy, random, sys
TB = chess.syzygy.open_tablebase(sys.argv[1])

def mate_in(board, n):
    """True if side to move can force mate in n moves."""
    for m in board.legal_moves:
        board.push(m)
        if board.is_checkmate():
            board.pop(); return True
        if n > 1 and not board.is_stalemate() and not board.is_insufficient_material():
            ok = all(_reply(board, r, n) for r in list(board.legal_moves))
            board.pop()
            if ok: return True
        else:
            board.pop()
    return False

def _reply(board, r, n):
    board.push(r)
    res = mate_in(board, n - 1)
    board.pop()
    return res

def first_moves(board, n):
    out = []
    for m in board.legal_moves:
        board.push(m)
        if board.is_checkmate(): out.append(m.uci())
        elif n > 1 and not board.is_stalemate() and not board.is_insufficient_material() and all(_reply(board, r, n) for r in list(board.legal_moves)):
            out.append(m.uci())
        board.pop()
    return out

rng = random.Random(int(sys.argv[2]))
found = 0
for _ in range(100000):
    b = chess.Board(None)
    sq = rng.sample(range(64), 3)
    b.set_piece_at(sq[0], chess.Piece(chess.KING, chess.WHITE))
    b.set_piece_at(sq[1], chess.Piece(chess.KING, chess.BLACK))
    b.set_piece_at(sq[2], chess.Piece(chess.ROOK, chess.WHITE))
    if not b.is_valid(): continue
    if mate_in(b, 1) or not mate_in(b, 2): continue
    print(b.fen(), "mate-in-2 first moves", first_moves(b, 2), "dtz", TB.probe_dtz(b))
    found += 1
    if found >= 3: break
