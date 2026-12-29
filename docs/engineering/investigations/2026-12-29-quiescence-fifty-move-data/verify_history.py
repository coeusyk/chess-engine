"""Check the mate claims of fuzz_history.py with the game history under the fifty-move rule.

Usage: python3 verify_history.py REFERENCE.jar MateProver.java MATES.jsonl [MATES.jsonl ...]
"""
import json, subprocess, sys
jar, prover = sys.argv[1], sys.argv[2]
recs=[json.loads(l) for f in sys.argv[3:] for l in open(f)]
claims={}
for r in recs:
    mv=(r["pv"] or [r["best"]])[0] if r["mate"]>0 else "-"
    if r["mate"]!=0: claims.setdefault((r["base"]," ".join(r["hist"]),r["mate"],mv), r)
open_=list(claims); res={}
for budget in (600000, 20000000):
    un=[]
    for i in range(0,len(open_),200):
        batch=open_[i:i+200]
        q="".join("\t".join(("move" if m>0 else "mated", f, h, mv, str(abs(m))))+"\n" for f,h,m,mv in batch)
        out=subprocess.run(["java","-Xmx1g","-cp",jar,prover,str(budget)],input=q,capture_output=True,text=True,check=True).stdout.splitlines()
        for c,l in zip(batch,out):
            p,rf=[int(x) for x in l.split("\t")[:2]]
            if p: res[c]="true"
            elif rf>=abs(c[2]): res[c]="false"
            else: un.append(c)
    open_=un
for c in open_: res[c]="unresolved"
print("claims",len(claims),{k:sum(v==k for v in res.values()) for k in ("true","false","unresolved")})
for c,v in res.items():
    if v!="true": print(v, json.dumps(claims[c]))
