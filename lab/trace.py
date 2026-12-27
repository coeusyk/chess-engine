"""Full call accounting of fixed-depth searches.
   python3 lab/trace.py SHARD NSHARDS OUT.jsonl
Per position and evaluator: a develop search with a node limit picks the depth D, develop searches to D for the
reference lines, then the instrumented build searches to D three times (new game each). Pass 1 is develop's tree,
passes 2 and 3 try first the move that cut at the same position in the pass before."""
import json, re, subprocess, sys
from multiprocessing import Pool

NET = "networks/empyrean-1/empyrean-1.nnue"


class Engine:
    def __init__(self, jar, ev, *jvm):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", *jvm, "-jar", jar],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1)
        self.w("uci"); self.until("uciok"); self.w("setoption name Hash value 16")
        if ev == "nnue":
            self.w("setoption name StrictNnue value true"); self.w("setoption name EvalFile value " + NET)
            self.w("setoption name EvalType value NNUE")
        self.w("isready")
        boot = self.until("readyok")
        if ev == "nnue":
            assert any("490f82163824" in l for l in boot) and not any("without the vector" in l for l in boot), boot

    def w(self, s):
        self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def until(self, t):
        r = []
        for l in self.p.stdout:
            l = l.rstrip(); r.append(l)
            if l.startswith(t):
                return r
        raise RuntimeError("engine ended: " + str(r[-5:]))

    def go(self, fen, what):
        self.w("ucinewgame"); self.w("isready"); self.until("readyok")
        self.w("position fen " + fen); self.w("go " + what)
        return self.until("bestmove")

    def close(self):
        self.w("quit"); self.p.wait(30)


def lines(r):
    return [re.sub(r" (time|nps|hashfull) \d+", "", l) for l in r
            if l.startswith("info depth") or l.startswith("bestmove")]


def task(t):
    name, i, fen, ev = t
    rec = {"set": name, "i": i, "ev": ev}
    try:
        base = Engine("lab-jars/base.jar", ev, "-Xmx600m")
        probe = base.go(fen, "nodes 1500000")
        depths = [int(m[1]) for l in probe if (m := re.match(r"info depth (\d+) ", l))]
        rec["D"] = d = max(depths)
        ref = lines(base.go(fen, "depth %d" % d))
        base.close()
        cand = Engine("lab-jars/cand.jar", ev, "-Xmx2200m", "-Dvex.trace=true")
        rec["passes"] = []
        for k in range(3):
            r = cand.go(fen, "depth %d" % d)
            tr = [l for l in r if l.startswith("info string trace ")]
            rec["passes"].append(json.loads(tr[-1][len("info string trace "):]))
            got = lines(r)
            if k == 0:
                rec["same"] = got == ref
            rec.setdefault("best", []).append(got[-1].split()[1])
        cand.close()
    except Exception as e:  # keep the other positions; the summary counts failures
        rec["error"] = repr(e)[:300]
    return rec


if __name__ == "__main__":
    shard, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    tasks = []
    for name in ("bench31", "middle40"):
        fens = [f for f in open("lab/%s.fens" % name).read().split("\n") if f.strip()]
        tasks += [(name, i, f, ev) for i, f in enumerate(fens) for ev in ("classical", "nnue")]
    mine = tasks[shard::n]
    with Pool(4) as pool, open(out, "w") as o:
        for rec in pool.imap_unordered(task, mine, chunksize=1):
            o.write(json.dumps(rec, separators=(",", ":")) + "\n"); o.flush()
            p = rec.get("passes")
            print(rec["set"], rec["i"], rec["ev"], "D", rec.get("D"), "same", rec.get("same"),
                  "tot", [x["tot"] for x in p] if p else rec.get("error"), flush=True)
