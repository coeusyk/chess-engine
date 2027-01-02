import json
V=["--add-modules","jdk.incubator.vector"]
GC="-Xlog:gc*=info,gc+ergo*=debug,gc+heap=debug,safepoint=info:file=gc/{run}.log:uptime,level,tags:filecount=0"
def arm(name, net, threads=1, vector=True, jvm=(), go=("position startpos","go depth 13"), gc=True, before=()):
    c=["uci"]+([f"setoption name Threads value {threads}"] if threads>1 else [])+list(before)
    if net: c+=["setoption name StrictNnue value true",f"setoption name EvalFile value {net}.nnue","setoption name EvalType value NNUE"]
    return {"name":name,"jvm":(V if vector else [])+list(jvm)+([GC] if gc else [])+["-jar","new.jar"],"commands":c,"go":list(go)}
H,E,P,S1="h512_s8_a","empyrean-1","pad512","h512_s1_a"
E1=[arm("h512 t4",H,4),arm("h512 t4 nolog",H,4,gc=False),arm("pad512 t4",P,4),arm("h512s1 t4",S1,4),arm("e1 t4",E,4),arm("classical t4",None,4),
    arm("h512 t1",H,1),arm("h512 t2",H,2),arm("h512 t8",H,8),arm("e1 t8",E,8),arm("e1 t1",E,1),arm("pad512 t1",P,1),arm("h512 t4 plain",H,4,vector=False),arm("classical t1",None,1),arm("classical t8",None,8),arm("h512 t8 plain",H,8,vector=False)]
json.dump(E1,open("e1.json","w"),indent=1)

# E2: the compiler's own log. {run}.jit has the start and the end of every compilation and every deoptimization.
J=["-XX:+UnlockDiagnosticVMOptions","-XX:+LogCompilation","-XX:LogFile=jit/{run}.jit"]
E2=[arm("h512 t4 jit",H,4,jvm=J),arm("e1 t4 jit",E,4,jvm=J),arm("h512 t8 jit",H,8,jvm=J),arm("h512 t1 jit",H,1,jvm=J)]
json.dump(E2,open("e2.json","w"),indent=1)

# E3: one variable at a time around the anomaly. Flags are diagnostics, a jar cannot set them.
W=["position startpos","go depth 10","setoption name Threads value 4","go depth 13"]
W8=["position startpos","go depth 10","setoption name Threads value 8","go depth 13"]
X="-XX:+UnlockExperimentalVMOptions"
E3=[arm("t4 base",H,4),arm("t8 base",H,8),
    arm("t4 warm 1 thread",H,1,go=W),arm("t8 warm 1 thread",H,1,go=W8),
    arm("t4 eden 10pct",H,4,jvm=[X,"-XX:G1MaxNewSizePercent=10"]),arm("t8 eden 10pct",H,8,jvm=[X,"-XX:G1MaxNewSizePercent=10"]),
    arm("t4 Xms96m",H,4,jvm=["-Xms96m"]),arm("t8 Xms96m",H,8,jvm=["-Xms96m"]),
    arm("t4 Xmx256m",H,4,jvm=["-Xmx256m"]),arm("t8 Xmx256m",H,8,jvm=["-Xmx256m"]),
    arm("t4 Serial",H,4,jvm=["-XX:+UseSerialGC"]),arm("t8 Serial",H,8,jvm=["-XX:+UseSerialGC"]),
    arm("t4 Parallel",H,4,jvm=["-XX:+UseParallelGC"]),
    arm("t4 MaxRAM 8g",H,4,jvm=["-XX:MaxRAM=8g"]),arm("t4 MaxRAM 16g",H,4,jvm=["-XX:MaxRAM=16g"]),arm("t4 MaxRAM 64g",H,4,jvm=["-XX:MaxRAM=64g"]),
    arm("e1 t4 MaxRAM 8g",E,4,jvm=["-XX:MaxRAM=8g"]),arm("e1 t4 MaxRAM 64g",E,4,jvm=["-XX:MaxRAM=64g"])]
json.dump(E3,open("e3.json","w"),indent=1)

# JFR: which code allocates, and when. profile settings, every thread.
R=["-XX:StartFlightRecording=settings=alloc.jfc,filename=jfr/{run}.jfr,dumponexit=true","-Xlog:jfr*=off"]
M=["position startpos","go movetime 4000"]
JF=[arm("h512 t4 jfr",H,4,jvm=R,go=M),arm("e1 t4 jfr",E,4,jvm=R,go=M),arm("e1 t8 jfr",E,8,jvm=R,go=M)]
json.dump(JF,open("jf.json","w"),indent=1)
# E4: is it permanent, and does it cost speed? 12 seconds from the start position.
L=["position startpos","go movetime 12000"]
E4=[arm(f"{n} t{t} long",net,t,go=L) for n,net in(("h512",H),("e1",E),("pad512",P)) for t in (1,4,8)]+[arm("classical t4 long",None,4,go=L),arm("h512 t4 plain long",H,4,vector=False,go=L)]
json.dump(E4,open("e4.json","w"),indent=1)

# E5: cause by intervention. Same jar; Diag runs one step before UciApplication.main.
def diag(name,net,threads,mode,go=("position startpos","go movetime 4000")):
    a=arm(name,net,threads,go=go); i=a["jvm"].index("-jar"); a["jvm"]=a["jvm"][:i]+["-cp","diag.jar;new.jar","coeusyk.game.chess.core.eval.nnue.Diag",mode]; return a
E5=[diag(f"{n} t{t} {m}",net,t,m) for n,net,ts in (("h512",H,(1,4,8)),("e1",E,(1,8))) for t in ts for m in ("none","pollute","warm","reverse")]
json.dump(E5,open("e5.json","w"),indent=1)

# E6: candidate remedies as a class in front of the unchanged jar. "same" is the unchanged source compiled the same way.
def var(name,net,threads,v,mode="none",go=("position startpos","go movetime 4000"),jvm=()):
    a=arm(name,net,threads,go=go,jvm=jvm); i=a["jvm"].index("-jar"); a["jvm"]=a["jvm"][:i]+["-cp",f"var-{v}.jar;new.jar","coeusyk.game.chess.core.eval.nnue.Diag",mode]; return a
E6=[var(f"{n} t{t} {v}",net,t,v) for n,net in(("h512",H),("e1",E)) for t in (1,4,8) for v in ("same","exact","full")]
json.dump(E6,open("e6.json","w"),indent=1)

# E7: who is affected. 256-bit vectors, few processors, and several engines at once as in a match of six games.
G=("position startpos","go movetime 4000")
A2=["-XX:UseAVX=2"]
def more(a,**k): a.update(k); return a
E7=[arm(f"{n} t{t} avx2",net,t,go=G,jvm=A2) for n,net in(("h512",H),("e1",E)) for t in (1,4,8)]
E7+=[more(arm(f"{n} t{t} 4cpu",net,t,go=G),affinity=0xF) for n,net in(("h512",H),("e1",E)) for t in (1,2,4)]
E7+=[more(arm(f"{n} t1 x6",net,1,go=G),parallel=6) for n,net in(("h512",H),("e1",E))]
json.dump(E7,open("e7.json","w"),indent=1)

# E8: does a newer Java have it too
import os; J25=os.environ.get("VEX_JAVA25","java25")
E8=[more(arm(f"{n} t{t} java25",net,t,go=G),java=J25) for n,net in(("h512",H),("e1",E)) for t in (1,4,8)]
json.dump(E8,open("e8.json","w"),indent=1)

# E9: a game of twelve searches in one process, then 20 idle seconds. Does the mode last, can it begin late, does the memory come back
MV="e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7 f1e1 b7b5 a4b3 d7d6 c2c3 e8g8 h2h3 c6a5 b3c2 c7c5 d2d4 d8c7 b1d2 c5d4".split()
GAME=[x for n in range(2,25,2) for x in ("position startpos moves "+" ".join(MV[:n]),"go movetime 1000")]+[20]
E9=[arm(f"{n} t{t} game",net,t,go=GAME) for n,net in(("h512",H),("e1",E)) for t in (1,4,8)]
json.dump(E9,open("e9.json","w"),indent=1)

# E10: the cause by its own switch. HotSpot adds up the failed class checks of all inlined methods and stops trusting the check at PerMethodTrapLimit (default 100).
def lim(name,net,t,n): return arm(f"{name} t{t} limit{n}",net,t,go=G,jvm=[f"-XX:PerMethodTrapLimit={n}"])
E10=[lim("h512",H,8,100),lim("h512",H,8,100000),lim("h512",H,4,100),lim("h512",H,4,100000),lim("h512",H,4,20),lim("e1",E,8,100),lim("e1",E,8,100000),lim("h512",H,1,100),lim("h512",H,1,100000)]
json.dump(E10,open("e10.json","w"),indent=1)
# E11: the compiler's log of the interventions and of the kernel variants
def logged(a): a=dict(a); a["name"]+=" jit"; i=a["jvm"].index("-cp"); a["jvm"]=a["jvm"][:i]+J+a["jvm"][i:]; return a
E11=[logged(diag(f"h512 t8 {m}",H,8,m)) for m in ("none","pollute","warm")]+[logged(var(f"{n} t8 {v}",net,8,v)) for n,net in(("h512",H),("e1",E)) for v in ("same","exact","full")]
json.dump(E11,open("e11.json","w"),indent=1)

# E12: the candidate in long searches, where speed is steady. E13: in the scenario of the registered sessions (fresh process, go depth 13), diagnostic only.
E12=[var(f"{n} t{t} {v if m == 'none' else 'warm'} long",net,t,v,m,go=L) for n,net in(("h512",H),("e1",E)) for t in (4,8) for v,m in (("same","none"),("exact","none"),("same","warm"))]
json.dump(E12,open("e12.json","w"),indent=1)
D13=("position startpos","go depth 13")
def plainvar(name,net,t,v): a=var(name,net,t,v,go=D13); i=a["jvm"].index("coeusyk.game.chess.core.eval.nnue.Diag"); a["jvm"]=a["jvm"][:i]+["coeusyk.game.chess.uci.UciApplication"]; return a
E13=[plainvar(f"{n} t{t} {v} d13",net,t,v) for n,net in(("h512",H),("e1",E)) for t in (1,4,8) for v in ("same","exact")]
json.dump(E13,open("e13.json","w"),indent=1)

# E14: the JVM's own account of its native memory, printed at exit
NMT=["-XX:NativeMemoryTracking=summary","-XX:+UnlockDiagnosticVMOptions","-XX:+PrintNMTStatistics"]

# E15: the limit at 20 forces the defect. Does the candidate hold there
LOW=["-XX:PerMethodTrapLimit=20"]
E15=[var(f"{n} t{t} {v} limit20",net,t,v,jvm=LOW) for n,net in(("h512",H),("e1",E)) for t in (4,8) for v in ("same","exact")]
json.dump(E15,open("e15.json","w"),indent=1)

# E16: a limit of 0 distrusts every class check from the start. Is the defect then certain with one thread, which a unit test could use
E16=[var(f"{n} t1 {v} limit0",net,1,v,jvm=["-XX:PerMethodTrapLimit=0"]) for n,net in(("h512",H),("e1",E)) for v in ("same","exact")]
json.dump(E16,open("e16.json","w"),indent=1)

# E17: the class restated after every operation, in the accumulator kernels (ops) and in all kernels (all), under the limit of 0
E17=[var(f"{n} t1 {v} limit0",net,1,v,jvm=["-XX:PerMethodTrapLimit=0"]) for n,net in(("h512",H),("e1",E)) for v in ("ops","all")]
json.dump(E17,open("e17.json","w"),indent=1)
# E18: the accumulator variant where the defect is forced less brutally, and at the default limit. E19: in the scenario of the registered sessions. E20: long searches
E18=[var(f"{n} t{t} ops limit20",net,t,"ops",jvm=LOW) for n,net in(("h512",H),("e1",E)) for t in (4,8)]+[var(f"{n} t{t} ops",net,t,"ops") for n,net in(("h512",H),("e1",E)) for t in (4,8)]
json.dump(E18,open("e18.json","w"),indent=1)
E19=[plainvar(f"{n} t{t} {v} second d13",net,t,v) for n,net in(("h512",H),("e1",E)) for t in (1,4,8) for v in ("same","ops")]
json.dump(E19,open("e19.json","w"),indent=1)
E20=[var(f"{n} t{t} {v} second long",net,t,v,go=L) for n,net in(("h512",H),("e1",E)) for t in (4,8) for v in ("same","ops")]
json.dump(E20,open("e20.json","w"),indent=1)

# E21: the compiler's log of the corrected kernels. E22: the game of E9 with them
E21=[logged(var(f"{n} t8 ops{s}",net,8,"ops",jvm=j)) for n,net in(("h512",H),("e1",E)) for s,j in (("",[]),(" limit20",LOW))]
json.dump(E21,open("e21.json","w"),indent=1)
E22=[var(f"{n} t{t} ops game",net,t,"ops",go=GAME) for n,net in(("h512",H),("e1",E)) for t in (4,8)]
json.dump(E22,open("e22.json","w"),indent=1)

# E23: the corrected kernels with 256-bit vectors
E23=[var(f"{n} t{t} {v} avx2",net,t,v,jvm=A2) for n,net in(("h512",H),("e1",E)) for t in (4,8) for v in ("same","ops")]
json.dump(E23,open("e23.json","w"),indent=1)
