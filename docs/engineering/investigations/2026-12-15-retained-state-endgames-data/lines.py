import random,sys,chess,chess.syzygy
rng=random.Random(519287); want={'defend a draw':100,'keep a win':100}; out=[]; seen=set()
with chess.syzygy.open_tablebase(sys.argv[1]) as t:
    def val(b):
        if b.is_checkmate(): return -2
        if b.is_stalemate() or b.is_insufficient_material(): return 0
        return t.probe_wdl(b)
    def keep(b):
        v=val(b); r=[]
        for m in list(b.legal_moves):
            b.push(m)
            if val(b)==-v: r.append(m)
            b.pop()
        return r
    while any(want.values()):
        b=chess.Board(None); wk,bk,p=rng.sample(range(64),3)
        if chess.square_rank(p) not in (1,2,3): continue
        b.set_piece_at(wk,chess.Piece(6,True)); b.set_piece_at(bk,chess.Piece(6,False)); b.set_piece_at(p,chess.Piece(1,True)); b.turn=rng.random()<.5
        if not b.is_valid() or b.is_game_over(): continue
        kind='keep a win' if b.turn and val(b)==2 else 'defend a draw' if not b.turn and val(b)==0 else None
        if not kind or not want[kind]: continue
        start=b.fen(); moves=[]; ok=True
        for ply in range(6):
            k=keep(b) if not b.is_game_over() else []
            if ply%2==0 and b.legal_moves.count()<2 or not k: ok=False; break
            m=rng.choice(k); moves.append(m.uci()); b.push(m)
        if not ok or b.is_game_over() or len(b.piece_map())!=3 or b.legal_moves.count()<3 or b.is_repetition(2): continue
        if next((chess.square_rank(s) for s in b.pieces(1,True)),9)>3: continue
        k=keep(b); key=b.board_fen()
        if len(k)!=1 or b.is_capture(k[0]) or k[0].promotion or key in seen: continue
        seen.add(key); want[kind]-=1; out.append(f"{kind}|{len(out)}\t{start}\t{' '.join(moves+[k[0].uci()])}")
print('\n'.join(out))
