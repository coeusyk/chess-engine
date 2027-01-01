import chess, chess.syzygy, random, sys, itertools
tb = chess.syzygy.open_tablebase("@SHARED@/tb/men34")
P = {'Q':chess.QUEEN,'R':chess.ROOK,'B':chess.BISHOP,'N':chess.KNIGHT}
def stalemates(x, y, tries, rng):
    # exhaustive: black king on a1-d1 (pawnless symmetry), B = black holding y pinned, A = white holding x
    out = []
    for bk in (chess.A1, chess.B1, chess.C1, chess.D1):
        base = chess.BB_KING_ATTACKS[bk]
        for wk in range(64):
            if wk == bk or chess.square_distance(wk, bk) < 2: continue
            for ys in range(64):
                if ys in (wk, bk): continue
                for xs in range(64):
                    if xs in (wk, bk, ys): continue
                    # x must pin y: x, y and the black king on one line with y between
                    if not (chess.between(xs, bk) & chess.BB_SQUARES[ys]) or (chess.between(xs, bk) & (chess.BB_SQUARES[wk])): continue
                    b = chess.Board(None)
                    b.set_piece_at(wk, chess.Piece(chess.KING, True)); b.set_piece_at(bk, chess.Piece(chess.KING, False))
                    b.set_piece_at(xs, chess.Piece(P[x], True)); b.set_piece_at(ys, chess.Piece(P[y], False))
                    b.turn = chess.BLACK
                    if b.is_stalemate() and b.is_valid(): out.append(b)
    return out
def preds(st):
    # undo a quiet white move
    res = []
    occ = st.occupied
    for sq in chess.scan_forward(st.occupied_co[chess.WHITE]):
        piece = st.piece_at(sq)
        probe = st.copy(); 
        for frm in chess.SquareSet(probe.attacks_mask(sq) & ~occ):
            b = st.copy(); b.remove_piece_at(sq); b.set_piece_at(frm, piece); b.turn = chess.WHITE
            if not b.is_valid(): continue
            mv = chess.Move(frm, sq)
            if mv in b.legal_moves: res.append((b, mv))
    return res
def main(x, y, tries, seed, want):
    rng = random.Random(seed)
    st = stalemates(x, y, tries, rng)
    print("stalemates", len(st), file=sys.stderr)
    seen = set(); found = 0
    rng.shuffle(st)
    for s in st:
        for b, mv in preds(s):
            f = b.fen()
            if f in seen: continue
            seen.add(f)
            if tb.probe_wdl(b) != 0: continue
            ok = True; drawers = []; losers = 0
            for m in b.legal_moves:
                c = b.copy(); c.push(m)
                if c.is_stalemate() and c.pieces_mask(P[y], False): drawers.append(m); continue
                if c.is_insufficient_material() or tb.probe_wdl(c) != 2: ok = False; break
                losers += 1
            if ok and drawers and losers:
                print(f + " | " + ",".join(m.uci() for m in drawers) + " | losing=" + str(losers)); found += 1
                if found >= want: return
    print("found", found, file=sys.stderr)
main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
