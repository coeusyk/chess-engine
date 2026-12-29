import subprocess, sys, time
JAR="@SHARED@/jars/develop-7b347c2b.jar"
def run(cmds, jar=JAR, jvm=(), want_info=False, timeout=60):
    p=subprocess.Popen(["java",*jvm,"--add-modules","jdk.incubator.vector","-jar",jar],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    out=[]
    def send(s): p.stdin.write(s+"\n"); p.stdin.flush()
    for c in cmds:
        send(c)
        if c.startswith("go"):
            while True:
                l=p.stdout.readline()
                if not l: break
                out.append(l.rstrip())
                if l.startswith("bestmove"): break
    send("quit"); p.wait(timeout=10)
    return out
def summary(out):
    infos=[l for l in out if l.startswith("info depth") and " score " in l]
    best=[l for l in out if l.startswith("bestmove")]
    res=[]
    for l in infos:
        t=l.split(); d=t[2]; i=t.index("score"); pv=t[t.index("pv")+1] if "pv" in t else "-"
        res.append(f"d{d}:{t[i+1]} {t[i+2]} {pv}")
    return res, best
