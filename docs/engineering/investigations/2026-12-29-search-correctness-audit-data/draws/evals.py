from uci_run import *
for f in ["8/8/8/3k4/8/8/8/2B1K3 w - - 0 1","8/8/8/3k4/8/8/8/1N2K3 w - - 0 1","8/8/8/3k4/8/8/8/1N2K1N1 w - - 0 1",
          "8/8/8/3k4/3p4/8/1B6/4K3 w - - 0 1", "8/8/8/3k4/3p4/8/4N3/4K3 w - - 0 1", "8/8/8/8/3p4/2k5/8/Q3K3 w - - 0 1"]:
    for ev in ("Classical","NNUE"):
        for d in (1,2,8):
            out=run([f"setoption name EvalType value {ev}","ucinewgame","position fen "+f,f"go depth {d}"])
            res,best=summary(out); print(f,ev,res[-1] if res else None,best[0])
