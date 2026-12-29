import chess, random, chess.syzygy, time
tb=chess.syzygy.open_tablebase('@SHARED@/tb/men34')
rng=random.Random(int(__import__('sys').argv[1]))
found=[]; t=time.time()
extras=[(chess.ROOK,),(chess.BISHOP,),(chess.KNIGHT,),(chess.QUEEN,)]
def wdl50(b):
    d=tb.probe_dtz(b)
    if d>0 and d+b.halfmove_clock<=100: return 1
    return 0
while time.time()-t<80 and len(found)<12:
    b=chess.Board(None)
    sq=rng.sample(range(64),4)
    b.set_piece_at(sq[0],chess.Piece(chess.KING,True)); b.set_piece_at(sq[1],chess.Piece(chess.KING,False))
    b.set_piece_at(sq[2],chess.Piece(chess.QUEEN,True)); b.set_piece_at(sq[3],chess.Piece(rng.choice([chess.ROOK,chess.ROOK,chess.BISHOP,chess.KNIGHT]),False))
    b.halfmove_clock=98; b.turn=True
    if not b.is_valid(): continue
    good=[]
    for m in b.legal_moves:
        if b.is_capture(m) or not b.gives_check(m): continue
        b.push(m)
        rep=list(b.legal_moves)
        ok=bool(rep)
        for r in rep:
            if b.is_capture(r): ok=False; break
            b.push(r)
            if not any(b.is_capture(c) and (b.push(c), b.is_checkmate(), b.pop())[1] for c in list(b.legal_moves)): ok=False
            b.pop()
            if not ok: break
        b.pop()
        if ok: good.append(m)
    if not good: continue
    # no mate in 1 and a real win must exist
    if any((b.push(m), b.is_checkmate(), b.pop())[1] for m in list(b.legal_moves)): continue
    wins=[]
    for m in b.legal_moves:
        b.push(m); d=tb.probe_dtz(b); c=b.halfmove_clock
        if d<0 and -d+c<=99 and c==0: wins.append(m)
        b.pop()
    if wins: found.append((b.fen(),[m.uci() for m in good],[m.uci() for m in wins])); print(found[-1],flush=True)
