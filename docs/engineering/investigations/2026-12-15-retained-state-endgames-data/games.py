"""How many games of a PGN reach king and pawn against king, and where a move there changed the outcome."""
import sys,collections,chess,chess.pgn,chess.syzygy
n=0;reach=0;err=collections.Counter();moves=0;res=collections.Counter();ex=[]
with chess.syzygy.open_tablebase(sys.argv[1]) as t:
    f=open(sys.argv[2],encoding='utf-8',errors='replace')
    while (g:=chess.pgn.read_game(f)) is not None:
        n+=1; b=g.board(); first=True; inside=False
        for m in g.mainline_moves():
            if len(b.piece_map())==3 and len(b.pieces(1,True)|b.pieces(1,False))==1:
                if not inside: reach+=1; inside=True; res[(t.probe_wdl(b),g.headers['Result'],'W' if b.turn else 'B')]+=1
                v=t.probe_wdl(b); moves+=1; who=g.headers['White' if b.turn else 'Black']; c=b.copy(); c.push(m)
                a=0 if c.is_stalemate() or c.is_insufficient_material() else 2 if c.is_checkmate() else -t.probe_wdl(c)
                if a<v: err[who]+=1; ex.append((b.fen(),m.uci(),v,a,who))
            b.push(m)
print('games',n,'reaching KPK',reach,'moves there',moves,'outcome-losing moves',dict(err)); print(ex[:8])
