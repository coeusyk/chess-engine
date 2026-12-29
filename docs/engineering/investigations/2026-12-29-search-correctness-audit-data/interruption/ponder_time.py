import sys, time, re
sys.path.insert(0, "@WORK@/work/c3")
from uci_drv import *
e = Eng(opts=[("Hash", 16)])
e.send("position startpos")
e.send("go ponder wtime 60000 btime 60000")
time.sleep(4)
t_hit = time.time()
e.send("ponderhit")
lines = []
e.wait("bestmove", 30, lines)
e.close()
infos = [(t, l) for t, l in e.log if l.startswith("info depth")]
for t, l in infos[-8:]:
    f = l.split()
    g = lambda k: f[f.index(k) + 1]
    print(f"wall-since-hit={t - t_hit:+.2f}s depth={g('depth')} nodes={g('nodes')} time={g('time')} nps={g('nps')}")
print([l for l in lines if l.startswith("bestmove")])
