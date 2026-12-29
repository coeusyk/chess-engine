import json, chess, chess.engine, sys, uci
from verify import prove, board_of
SF='@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2'
rs=[json.loads(l) for l in open('../out/bad_2.jsonl')]
F=[r['rec'] for r in rs if r['verdict'].startswith('FALSE')]
uci.JAR='@WORK@/wt/c1/engine-uci/target/engine-uci-0.9.0.jar'
def run(flag,evalt,recs):
    if evalt=='NNUE':
        flag=tuple(flag)

    e=uci.Eng(evalt,hash_mb=16,extra_jvm=flag); out=[]
    for r in recs:
        e.new()
        pos='position fen '+r['fen']+((' moves '+' '.join(r['moves'])) if r['moves'] else '')
        lines=e.go(pos,r['go']); inf=uci.parse(lines)
        out.append((inf[-1]['kind'],inf[-1]['val'],inf[-1]['pv'],lines[-1].split()[1]))
    e.close(); return out
sf=chess.engine.SimpleEngine.popen_uci(SF); sf.configure({'Hash':32})
def sfa(b,mv=None):
    kw={}
    if mv: kw['root_moves']=[chess.Move.from_uci(mv)]
    i=sf.analyse(b,chess.engine.Limit(nodes=1_500_000),**kw)
    s=i['score'].relative
    return str(s), i['pv'][0].uci()
res={}
for ev in sys.argv[1:]:
    recs=[r for r in F if r['ev']==ev]
    base=run((),ev,recs); fixed=run(('-Dc1.q50=true',),ev,recs)
    thrown=0; still=0
    for r,a,f in zip(recs,base,fixed):
        b=board_of(r)
        best=sfa(b); played=sfa(b,a[3])
        fm = f[0]=='mate' and f[1]>0
        print(ev,r['fen'],' '.join(r['moves']),'|',r['go'],'| dev:',a[0],a[1],a[3],'| fix:',f[0],f[1],f[3],'| SF played',played[0],'best',best[0],best[1],flush=True)
sf.quit()
