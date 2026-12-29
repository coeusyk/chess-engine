import subprocess, sys
JAR = '@SHARED@/jars/develop-7b347c2b.jar'
def run(position, depths, jvm=(), opts=()):
    p = subprocess.Popen(['java','-XX:+UseSerialGC','-Xmx512m','--add-modules','jdk.incubator.vector',*jvm,'-jar',JAR],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    def send(s): p.stdin.write(s+'\n'); p.stdin.flush()
    def until(t):
        out=[]
        while True:
            l=p.stdout.readline()
            if not l: raise RuntimeError(out[-5:])
            out.append(l.rstrip())
            if l.startswith(t): return out
    send('uci'); until('uciok')
    for n,v in opts: send(f'setoption name {n} value {v}')
    res=[]
    for d in depths:
        send('ucinewgame'); send('isready'); until('readyok')
        send(position); send(f'go depth {d}')
        out=until('bestmove')
        info=[l for l in out if l.startswith('info depth')][-1].split()
        sc=info[info.index('score')+1]+' '+info[info.index('score')+2]
        pv=' '.join(info[info.index('pv')+1:][:6]) if 'pv' in info else ''
        res.append(f'd{d} {out[-1].split()[1]} {sc} [{pv}]')
    send('quit'); p.wait(timeout=10)
    return res
