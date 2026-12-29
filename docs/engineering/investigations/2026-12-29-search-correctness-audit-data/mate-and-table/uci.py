import subprocess, re, os, time
JAR=os.environ.get('C1JAR','@SHARED@/jars/develop-7b347c2b.jar')
class Eng:
    def __init__(self, evalt='Classical', hash_mb=1, extra_jvm=()):
        self.p=subprocess.Popen(['java','-Xmx512m','--add-modules','jdk.incubator.vector',*os.environ.get('C1FLAGS','').split(),*extra_jvm,'-jar',JAR],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1,env=env)
        self.send('uci'); self.until('uciok')
        if evalt!='Classical' and JAR.endswith('0.9.0.jar'):
            self.send('setoption name EvalFile value @WORK@/wt/c1/networks/empyrean-1/empyrean-1.nnue')
        self.send(f'setoption name Hash value {hash_mb}')
        if evalt!='Classical':
            self.send(f'setoption name EvalType value {evalt}')
        self.send('isready'); self.until('readyok')
    def send(self,s): self.p.stdin.write(s+'\n'); self.p.stdin.flush()
    def until(self,prefix):
        out=[]
        while True:
            l=self.p.stdout.readline()
            if not l: raise RuntimeError('engine died: '+'\n'.join(out[-20:]))
            l=l.rstrip('\n'); out.append(l)
            if l.startswith(prefix): return out
    def go(self,pos,gocmd):
        self.send(pos); self.send(gocmd); return self.until('bestmove')
    def new(self):
        self.send('ucinewgame'); self.send('isready'); self.until('readyok')
    def close(self):
        try: self.send('quit'); self.p.wait(5)
        except Exception: self.p.kill()
INFO=re.compile(r'score (cp|mate) (-?\d+)')
def parse(lines):
    res=[]
    for l in lines:
        if not l.startswith('info '): continue
        m=INFO.search(l)
        if not m: continue
        d=re.search(r'\bdepth (\d+)',l); mp=re.search(r'multipv (\d+)',l)
        pv=l.split(' pv ',1)[1].split() if ' pv ' in l else []
        res.append(dict(kind=m.group(1),val=int(m.group(2)),depth=int(d.group(1)) if d else None,
                        multipv=int(mp.group(1)) if mp else 1,pv=pv,line=l))
    return res
