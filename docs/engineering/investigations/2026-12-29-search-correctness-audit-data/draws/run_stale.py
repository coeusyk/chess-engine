from uci_run import *
import sys
f=sys.argv[1]; ev=sys.argv[2]; jvm=sys.argv[3:]
for d in (1,2,3,4,5,6,8,10,12,16,20):
    out=run([f"setoption name EvalType value {ev}", "ucinewgame", "position fen "+f, f"go depth {d}"], jvm=jvm)
    res,best=summary(out)
    print(d, res[-1] if res else None, best)
