import json,sys
C=sys.argv[1]; W=sys.argv[2]
g={}
for s in ("validation","test"):
    for l in open(f"{C}/{s}.provenance.jsonl"):
        r=json.loads(l); g[r["fen4"]]=r["game_uids"][0]
miss=0; out=[]
for f in open(W+"/fens.txt"):
    k=" ".join(f.split()[:4]); v=g.get(k)
    if v is None: miss+=1; v="?"+k
    out.append(v)
open(W+"/out/games.txt","w").write("\n".join(out)+"\n"); print("missing",miss,"games",len(set(out)))
