"""Repeated work and table guidance. One job: an evaluator, a hash size, one sixth of the positions.
   python3 study.py EVAL(classical|PATH.nnue) HASH CHUNK BUDGET VARIANTS OUT.jsonl"""
import json, re, subprocess, sys

ev, hashmb, chunk, budget, variants, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(","), sys.argv[6]
ARGS = {
    "ref": [],
    "qprobe": ["-Dlab.qprobe=true"],
    "store_nmp": ["-Dlab.store=nmp"],
    "store_razor": ["-Dlab.store=razor"],
    "store_rfp": ["-Dlab.store=rfp"],
    "store_all": ["-Dlab.store=nmp,razor,rfp"],
    "both": ["-Dlab.qprobe=true", "-Dlab.store=nmp,razor,rfp"],
    "hash256": [],
    "fail_keep": ["-Dlab.faillow=keep"],
    "fail_none": ["-Dlab.faillow=none"],
    "tteval": ["-Dlab.tteval=true"],
    "no_asp": ["-Dvex.off=aspiration"],
    "asp_score": ["-Dlab.aspscore=true"],
}
fens = [f for name in ("lab/bench31.fens", "lab/middle40.fens") for f in open(name).read().split("\n") if f.strip()]


class Engine:
    def __init__(self, props, size):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx2g", *props, "-jar", "lab-jars/cand.jar"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.w("uci"); self.until("uciok"); self.w("setoption name Hash value %d" % size)
        if ev != "classical":
            self.w("setoption name StrictNnue value true"); self.w("setoption name EvalFile value " + ev)
            self.w("setoption name EvalType value NNUE")
        self.w("isready"); boot = self.until("readyok")
        if ev != "classical":
            assert any("490f82163824" in l for l in boot) and not any("without the vector" in l for l in boot), boot

    def w(self, s):
        self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def until(self, t):
        r = []
        for l in self.p.stdout:
            l = l.rstrip(); r.append(l)
            if l.startswith(t):
                return r
        raise SystemExit("engine ended: " + str(r[-5:]))

    def search(self, fen, go):
        self.w("ucinewgame"); self.w("isready"); self.until("readyok"); self.w("position fen " + fen); self.w(go)
        r = self.until("bestmove")
        lab = json.loads([l for l in r if l.startswith("info string lab ")][-1][len("info string lab "):])
        lines = [re.sub(r" (time|nps|hashfull) \d+", "", l) for l in r if l.startswith("info depth")]
        score = None
        for l in lines:
            m = re.search(r"score (cp|mate) (-?\d+)", l)
            if m:
                score = (m[1], int(m[2]))
        return lab, lines, r[-1].split()[1], score

    def close(self):
        self.w("quit"); self.p.wait(30)


rows = [{"fen": f, "ev": "classical" if ev == "classical" else "nnue", "hash": hashmb, "budget": budget, "v": {}} for f in fens[chunk::6]]
# the passive pass at the node budget gives the statistics and fixes the depth of every counterfactual
e = Engine(["-Dlab.stats=true"], hashmb)
for row in rows:
    lab, lines, best, _ = e.search(row["fen"], "go nodes %d" % budget)
    row["stats"], row["statsLines"], row["D"] = lab, lines, lab["depth"]
e.close()
for name in variants:
    e = Engine(ARGS[name], 256 if name == "hash256" else hashmb)
    for row in rows:
        if row["D"] < 1:
            continue
        lab, lines, best, score = e.search(row["fen"], "go depth %d" % row["D"])
        row["v"][name] = {"calls": lab["calls"], "ab": lab["ab"], "qs": lab["qs"], "evals": lab["evals"], "best": best, "score": score}
        if name == "ref":
            # statistics must not change the tree: the lines of the depths both runs completed are the same
            row["sameTree"] = lines == row["statsLines"][:len(lines)]
    e.close()
with open(out, "w") as f:
    for row in rows:
        row.pop("statsLines")
        f.write(json.dumps(row, separators=(",", ":")) + "\n")
print(out, len(rows), "positions, same tree", sum(r.get("sameTree", False) for r in rows), "depths", [r["D"] for r in rows])
