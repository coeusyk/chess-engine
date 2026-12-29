import sys, time, chess
sys.path.insert(0, "@WORK@/work/c3")
from uci_drv import *
for T in (1, 4):
    e = Eng(opts=[("Hash", 16), ("Threads", T)])
    for N in (1000, 10000, 100000, 1000000):
        res = []
        for i in range(8):
            e.send("ucinewgame"); e.send("position startpos moves e2e4 e7e5 g1f3 b8c6")
            e.send(f"go nodes {N}")
            lines = []
            e.wait("bestmove", 30, lines)
            d = [int(l.split()[2]) for l in lines if l.startswith("info depth")]
            res.append((max(d) if d else 0, lines[-1].split()[1]))
        print("threads", T, "nodes", N, "(main depth, bestmove):", res)
    e.close()
