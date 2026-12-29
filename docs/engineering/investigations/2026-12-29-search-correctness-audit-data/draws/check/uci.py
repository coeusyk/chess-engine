import subprocess
JAR="@SHARED@/jars/develop-7b347c2b.jar"
class E:
    def __init__(self, opts=()):
        self.p=subprocess.Popen(["java","--add-modules","jdk.incubator.vector","-jar",JAR],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        self.send("uci"); self.until("uciok")
        for n,v in opts: self.send(f"setoption name {n} value {v}")
        self.send("isready"); self.until("readyok")
    def send(self,s): self.p.stdin.write(s+"\n"); self.p.stdin.flush()
    def until(self,t):
        out=[]
        while True:
            l=self.p.stdout.readline()
            if not l: raise RuntimeError("eof")
            out.append(l.strip())
            if l.startswith(t): return out
    def go(self,pos,cmd):
        self.send("ucinewgame"); self.send(pos); self.send(cmd)
        return self.until("bestmove")
    def close(self): self.send("quit"); self.p.wait(timeout=10)
def lines(out):
    res={}
    for l in out:
        t=l.split()
        if l.startswith("info") and " score " in l and " pv " in l:
            i=t.index("score"); mv=t[t.index("pv")+1]
            res[mv]=(t[i+1],int(t[i+2]),int(t[t.index("depth")+1]))
    return res
