from uci_run import *
for f in ["8/8/3k4/5n2/3P4/8/1B6/4K3 b - - 0 1"]:
    for ev in ("Classical","NNUE"):
        for d in (1,2,3,4,6,8,12):
            out=run([f"setoption name EvalType value {ev}","ucinewgame","position fen "+f,f"go depth {d}"])
            res,best=summary(out); print(f,ev,res[-1] if res else None,best[0])
