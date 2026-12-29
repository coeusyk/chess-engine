from uci_run import *
import sys, re
files=sys.argv[1]; ev=sys.argv[2]; depth=int(sys.argv[3]); jvm=sys.argv[4:]
for line in open(files):
    if "|" not in line: continue
    f=line.split("|")[0].strip(); want=line.split("pv=")[1].split()[0]
    out=run([f"setoption name EvalType value {ev}", "ucinewgame", "position fen "+f, f"go depth {depth}"], jvm=jvm)
    res,best=summary(out)
    print(f, "want", want, "|", best[0], "|", " ".join(res[::max(1,len(res)//8)] + res[-1:]), flush=True)
