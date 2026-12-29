from uci_run import *
for ev in ("Classical","NNUE"):
    out=run([f"setoption name EvalType value {ev}","ucinewgame","position fen 8/8/3k4/8/8/8/8/B1B1K3 w - - 0 1","go depth 8"])
    res,best=summary(out); print(ev,res[-1],best)
