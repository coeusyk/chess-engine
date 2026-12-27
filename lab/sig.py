"""UCI signature of a build: every info line without its time fields, and the best move, per position.
   python3 sig.py JAR EVAL(classical|PATH.nnue) FENS DEPTH OUT.json [jvm args...]"""
import json,re,subprocess,sys,time
jar,ev,fens,depth,out=sys.argv[1:6]; jvm=sys.argv[6:]
p=subprocess.Popen(["java","--add-modules","jdk.incubator.vector","-Xmx1g",*jvm,"-jar",jar],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
def w(s): p.stdin.write(s+"\n"); p.stdin.flush()
def until(t):
    r=[]
    for l in p.stdout:
        l=l.rstrip(); r.append(l)
        if l.startswith(t): return r
    raise SystemExit("engine ended: "+str(r[-3:]))
w("uci"); until("uciok"); w("setoption name Hash value 16"); boot=[]
if ev!="classical":
    w("setoption name StrictNnue value true"); w("setoption name EvalFile value "+ev); w("setoption name EvalType value NNUE")
w("isready"); boot=until("readyok")
if ev!="classical": assert any("490f82163824" in l for l in boot) and not any("without the vector" in l for l in boot),boot
rows=[]; T0=time.time()
for f in open(fens).read().split("\n"):
    if not f.strip(): continue
    w("ucinewgame"); w("isready"); until("readyok"); w("position fen "+f); t=time.perf_counter(); w("go depth "+depth); r=until("bestmove"); dt=time.perf_counter()-t
    lines=[re.sub(r" (time|nps|hashfull) \d+","",l) for l in r if l.startswith("info depth") or l.startswith("bestmove")]
    n=[int(m[1]) for l in r if (m:=re.search(r" nodes (\d+)",l))]
    lab=[[int(x) for x in l.split()[3:]] for l in r if l.startswith("info string lab ")]
    rows.append({"fen":f,"lines":lines,"nodes":n[-1] if n else 0,"s":dt,"lab":lab[-1] if lab else None})
w("quit"); p.wait(10); json.dump(rows,open(out,"w"),indent=0)
print(out.split("/")[-1],len(rows),"positions, nodes",sum(r["nodes"] for r in rows),"seconds %.1f"%sum(r["s"] for r in rows))
