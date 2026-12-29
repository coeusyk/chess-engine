import chess, random, sys
from rootdraw import Engine
rng=random.Random(int(sys.argv[1])); e=Engine(sys.argv[2]); e.send("setoption name MultiPV value 1")
def forced_draw_move(b):
    out=[]
    for m in b.legal_moves:
        if b.is_zeroing(m): continue
        b.push(m)
        ok=not b.is_checkmate() and any(b.legal_moves)
        if ok:
            for r in b.legal_moves:
                if b.is_zeroing(r): ok=False; break
                b.push(r); mate=b.is_checkmate(); b.pop()
                if mate: ok=False; break
        b.pop()
        if ok: out.append(m.uci())
    return out
n=0; miss={}; ex={}; depths=[3,4,5,6,8,10]
while n<60:
    b=chess.Board(None)
    x=rng.choice(['Q','R','QR','QRn','RRb','Qbn','QRBn'])
    sq=rng.sample(range(64),2+len(x))
    b.set_piece_at(sq[0],chess.Piece.from_symbol('K')); b.set_piece_at(sq[1],chess.Piece.from_symbol('k'))
    for s,c in zip(sq[2:],x): b.set_piece_at(s,chess.Piece.from_symbol(c))
    b.turn=chess.BLACK
    if not b.is_valid() or b.is_game_over(): continue
    b.halfmove_clock=98
    good=forced_draw_move(b)
    if not good: continue
    n+=1
    for d in depths:
        e.send("ucinewgame"); e.send("position fen "+b.fen()); e.send(f"go depth {d}")
        last=None; best=None
        for l in e.p.stdout:
            t=l.split()
            if t[:1]==['info'] and 'score' in t: i=t.index('score'); last=(t[i+1],int(t[i+2]))
            if t[:1]==['bestmove']: best=t[1]; break
        # one legal move answers without a search
        if len(list(b.legal_moves))==1: continue
        bad = (last is None) or last!=('cp',0)
        if bad:
            miss[d]=miss.get(d,0)+1; ex.setdefault(d,(b.fen(),last,best,good[:4]))
print("positions",n,"misses by depth",miss)
for d,v in sorted(ex.items()): print(d,v)
