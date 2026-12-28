"""Late quiets skipped by late_quiet_static to a fixed depth, develop and candidate. python3 lab/skips.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import requal as q
for ev in q.EVALS:
    for name, d in q.SETS:
        tot = {}
        for jar in ("basecount", "candcount"):
            e = q.Engine(jar, ev, 16, ("-Dlab.count=true",)); sk = en = 0
            for fen in q.fens(name):
                for x in e.search(fen, f"go depth {d}"):
                    if x.startswith(f"info string lab skips {d} "): sk += int(x.split()[-1])
                    if x.startswith(f"info string lab depth {d} "): en += int(x.split()[-1])
            e.close(); tot[jar] = (sk, en)
        (a, x), (b, y) = tot["candcount"], tot["basecount"]
        print(f"SKIPS {ev} {name}: candidate {a} develop {b}, per 1000 entries {1000*a/x:.1f} and {1000*b/y:.1f}", flush=True)
