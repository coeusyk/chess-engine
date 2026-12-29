# Own UCI driver: repeat a random sample of their fixed-node searches and compare move/score; also print what the engine says about the evaluator.
import subprocess,json,glob,random,sys,os
C='@WORK@/work/d/classify'
JAR='@SHARED@/jars/develop-7b347c2b.jar'
T={json.loads(l)['key']:json.loads(l) for f in ('a1','a2') for l in open(f'{C}/{f}.tasks.jsonl')}
R={}
for f in glob.glob(C+'/a[12]/*.jsonl'):
    for l in open(f): r=json.loads(l); R[r['key']]=r
env={k:v for k,v in os.environ.items() if k not in ('JAVA_TOOL_OPTIONS','_JAVA_OPTIONS')}
def run(ev,keys):
    p=subprocess.Popen(['java','-Xss8m','--add-modules','jdk.incubator.vector','-jar',JAR],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env,bufsize=1,stderr=subprocess.DEVNULL)
    def s(x): p.stdin.write(x+'\n'); p.stdin.flush()
    def until(pre):
        o=[]
        while True:
            l=p.stdout.readline().rstrip(); o.append(l)
            if l.startswith(pre): return o
    s('uci'); u=until('uciok'); 
    print([l for l in u if 'EvalType' in l or 'EvalFile' in l or 'StrictNnue' in l or 'UseNNUE' in l])
    for k,v in (('Hash','64'),('Threads','1'),('OwnBook','false'),('EvalType','NNUE' if ev=='empyrean' else 'Classical'),('StrictNnue','true')): s(f'setoption name {k} value {v}')
    s('isready'); print([l for l in until('readyok') if l!='readyok'][:3])
    same=0; strings=set()
    for key in keys:
        t=T[key]; s('ucinewgame'); s('isready'); until('readyok')
        s('position fen '+t['start']+(' moves '+' '.join(t['moves']) if t['moves'] else '')); s(f"go nodes {t['nodes']}")
        o=until('bestmove'); m=o[-1].split()[1]
        strings|={l for l in o if l.startswith('info string')}
        ok=m==R[key]['move']; same+=ok
        if not ok: print('differs',key,m,R[key]['move'])
    print(ev,'same move',same,'of',len(keys),list(strings)[:3]); s('quit')
rng=random.Random(99)
for ev in ('classical','empyrean'):
    a=rng.sample(sorted(k for k in R if k.endswith(f'|{ev}|200000')),30); b=rng.sample(sorted(k for k in R if k.endswith(f'|{ev}|2000000')),8)
    run(ev,a+b)
