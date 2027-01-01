import chess, chess.engine, pickle, sys, collections
SF="@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2"
TB="@SHARED@/tb/men34"
e=chess.engine.SimpleEngine.popen_uci(SF); e.configure({"SyzygyPath":TB,"Hash":64})
def res(score):  # from side to move's view
    if score.is_mate(): return 1 if score.mate()>0 else -1
    c=score.score()
    return 1 if c>250 else (-1 if c<-250 else 0)
def judge(fen, move=None, nodes=300000):
    b=chess.Board(fen)
    kw={}
    if move: kw["root_moves"]=[chess.Move.from_uci(move)]
    i=e.analyse(b, chess.engine.Limit(nodes=nodes), game=object(), **kw)
    return res(i["score"].pov(b.turn)), str(i["score"].pov(b.turn))
cases=pickle.load(open(sys.argv[1],"rb"))
depths=[int(x) for x in sys.argv[2].split(",")]
root={}; out=collections.Counter(); ex=[]
for d,fen,a,b in cases:
    if d not in depths: continue
    ma=a.split(":")[0]; mb=b.split(":")[0]
    if ma=="none" or mb=="none": continue
    if fen not in root: root[fen]=judge(fen)
    r=root[fen]
    if r[0]==-1: out["rootlost"]+=1; continue
    ja=judge(fen,ma); jb=judge(fen,mb)
    k=("root",r[0],"dev",ja[0],"fix",jb[0]); out[k]+=1
    if ja[0]!=jb[0]: ex.append((d,fen,ma,ja,mb,jb,a,b,r))
print(out)
for x in ex[:40]: print(x)
e.quit()
pickle.dump(ex,open(sys.argv[3],"wb"))
