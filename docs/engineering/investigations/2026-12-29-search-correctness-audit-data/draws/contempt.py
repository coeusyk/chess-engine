from uci_run import *
for f in ["4k3/8/8/8/8/8/8/1Q2K3 w - - 99 80","4k3/8/8/8/8/8/8/1Q2K3 b - - 99 80","4k3/8/8/8/8/8/8/1N2K1N1 w - - 99 80"]:
    out=run(["setoption name Contempt value 50","setoption name MultiPV value 40","ucinewgame","position fen "+f,"go depth 4"])
    scores={}
    for l in out:
        t=l.split()
        if "score" in t and t[:3]==["info","depth","4"]:
            i=t.index("score"); scores[(t[i+1],t[i+2])]=scores.get((t[i+1],t[i+2]),0)+1
    print(f,scores)
# stalemate child versus repetition child under contempt
