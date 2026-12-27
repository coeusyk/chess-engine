"""uci_trace.py OUT FENS GO classical|NET java...   every info line per position without timing fields"""
import subprocess,sys,re
out,fens,go,ev=sys.argv[1:5]; cmd=sys.argv[5:]
p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
def s(x): p.stdin.write(x+'\n'); p.stdin.flush()
def until(w):
    r=[]
    for l in p.stdout:
        l=l.rstrip('\n'); r.append(l)
        if l.startswith(w): return r
    raise SystemExit('engine died')
s('uci'); until('uciok')
for o in (['setoption name Hash value 64','setoption name OwnBook value false']+([] if ev=='classical' else ['setoption name EvalType value NNUE',f'setoption name EvalFile value {ev}'])): s(o)
s('isready'); head=until('readyok')
with open(out,'w') as f:
    for l in head:
        if 'string' in l: f.write('# '+l+'\n')
    for i,l in enumerate(open(fens)):
        fen=l.rstrip('\n').split('\t')[0]
        s('ucinewgame'); s('position fen '+fen); s(go)
        for r in until('bestmove'):
            r=re.sub(r' (time|nps|hashfull) \d+','',r)
            f.write(f'{i}\t{r}\n')
s('quit'); p.wait()
