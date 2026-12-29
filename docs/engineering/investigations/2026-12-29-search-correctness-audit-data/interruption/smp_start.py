import sys, time
sys.path.insert(0, "@WORK@/work/c3")
from uci_drv import *
for opts in ([("Threads", 4), ("EvalType", "NNUE")], [("EvalType", "NNUE")], [("Threads", 4)]):
    e = Eng(opts=opts)
    for k in range(3):
        e.send("position startpos")
        t = time.time(); e.send("go depth 60")
        first = e.wait("info depth", 20)
        dt = time.time() - t
        time.sleep(0.5); e.send("stop"); lines=[]; e.wait("bestmove", 20, lines)
        print(opts, "go", k, "first info after %.2fs" % dt, first[:60] if first else None, "|", lines[-1])
    e.close()
