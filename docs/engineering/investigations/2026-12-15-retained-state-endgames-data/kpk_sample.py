"""Random KPK positions where one move keeps the outcome, judged by local Syzygy files. Output: id, FEN, the saving move."""
import random,sys,chess,chess.syzygy
rng=random.Random(20261215); want={'defend a draw':150,'keep a win':150}; out=[]; seen=set()
with chess.syzygy.open_tablebase(sys.argv[1]) as t:
    def val(b):
        if b.is_checkmate(): return -2
        if b.is_stalemate() or b.is_insufficient_material(): return 0
        return t.probe_wdl(b)
    while any(want.values()):
        b=chess.Board(None); wk,bk,p=rng.sample(range(64),3)
        if chess.square_rank(p) in (0,7): continue
        b.set_piece_at(wk,chess.Piece(6,True)); b.set_piece_at(bk,chess.Piece(6,False)); b.set_piece_at(p,chess.Piece(1,True)); b.turn=rng.random()<.5
        if not b.is_valid() or b.fen() in seen or b.is_game_over() or b.legal_moves.count()<3: continue
        seen.add(b.fen()); v=val(b); kind='keep a win' if b.turn and v==2 else 'defend a draw' if not b.turn and v==0 else None
        if not kind or not want[kind]: continue
        good=[]
        for m in list(b.legal_moves):
            b.push(m)
            if val(b)==-v: good.append(m.uci())
            b.pop()
        if len(good)==1 and b.legal_moves.count()>1:
            # not decided at sight: the saving move is no capture of the pawn and no promotion
            m=chess.Move.from_uci(good[0])
            if b.is_capture(m) or m.promotion: continue
            want[kind]-=1; out.append(f"{kind}\t{b.fen()}\t{good[0]}")
print('\n'.join(out))
