import chess, random, subprocess, sys
from rootdraw import Engine
SF="@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2"
sf=subprocess.Popen([SF],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
def sfsend(s): sf.stdin.write(s+"\n"); sf.stdin.flush()
def sfmate(f):
    sfsend("ucinewgame"); sfsend("position fen "+f); sfsend("go depth 30 nodes 3000000"); last=None
    for l in sf.stdout:
        t=l.split()
        if 'score' in t: i=t.index('score'); last=(t[i+1],int(t[i+2]))
        if l.startswith('bestmove'): return last
rng=random.Random(int(sys.argv[1]))
e=Engine()
e.send("setoption name MultiPV value 1")
want={1:6,2:12,3:12,4:6}
got={}; fails=[]; n=0
while any(want[k]>got.get(k,0) for k in want) and n<20000:
    n+=1
    b=chess.Board(None)
    x=rng.choice(['Q','R','RR','Rp','Qr'])
    sq=rng.sample(range(64),2+len(x))
    b.set_piece_at(sq[0],chess.Piece.from_symbol('K')); b.set_piece_at(sq[1],chess.Piece.from_symbol('k'))
    ok=True
    for s,c in zip(sq[2:],x):
        if c=='p' and chess.square_rank(s) in (0,7): ok=False
        b.set_piece_at(s,chess.Piece.from_symbol(c))
    if not ok or not b.is_valid() or b.is_game_over(): continue
    m=sfmate(b.fen())
    if not m or m[0]!='mate' or m[1]<=0 or m[1]>4 or got.get(m[1],0)>=want[m[1]]: continue
    N=m[1]; d=2*N-1
    f=b.fen().split()
    # the oracle mate must be the same without captures resetting the clock
    res={}
    for label,h,warm in (("on100",100-d,False),("over",101-d,False),("warm_over",101-d,True),("warm_on",100-d,True)):
        f[4]=str(h); g=" ".join(f)
        if not warm: e.send("ucinewgame")
        else:
            e.send("ucinewgame"); f0=f.copy(); f0[4]='0'; e.send("position fen "+" ".join(f0)); e.send(f"go depth {d+7}")
            for l in e.p.stdout:
                if l.startswith('bestmove'): break
        e.send("position fen "+g); e.send(f"go depth {d+6}")
        last=None
        for l in e.p.stdout:
            t=l.split()
            if 'score' in t and t[0]=='info': i=t.index('score'); last=(t[i+1],int(t[i+2])); pv=t[t.index('pv')+1:] if 'pv' in t else []
            if l.startswith('bestmove'): break
        res[label]=(h,last,pv)
    got[N]=got.get(N,0)+1
    # captures by the defender reset the clock, so a longer mate may remain when the clock is one too high
    for label,(h,last,pv) in res.items():
        if label.endswith("on100") or label=="warm_on" or N==1:
            if last!=('mate',N): fails.append((b.fen(),N,label,h,last,pv))
        else:
            if last==('mate',N):
                # verify the line: a mate at exactly d plies can only stand if the clock was reset on the way
                c=chess.Board(" ".join(b.fen().split()[:4]+[str(h),'1'])); reset=False
                for u in pv[:d]:
                    mv=chess.Move.from_uci(u)
                    if c.is_capture(mv) or c.piece_type_at(mv.from_square)==chess.PAWN: reset=True
                    c.push(mv)
                if not reset: fails.append((b.fen(),N,label,h,last,pv))
print("seed",sys.argv[1],"tested",got,"fails",len(fails))
for x in fails[:12]: print(x)
