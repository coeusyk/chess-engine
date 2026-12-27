"""Measured bounds: entries to the same depth when a perfect mechanism is given.
   python3 lab/trace2.py SHARD NSHARDS OUT.jsonl
Depths and develop's first-pass totals come from lab/depths.json (the lab/trace.py run). In each variant pass 1 runs
with no knowledge and later passes use what the pass before found. A fresh process per variant."""
import json, sys
from multiprocessing import Pool
from trace import Engine, lines

VARIANTS = {  # name: (oracle, passes, extra jvm arguments)
    "asp": ("asp", 2, []),
    "null": ("null", 2, []),
    "aspOrder": ("asp,order", 3, []),
    "noasp": ("order", 3, ["-Dvex.off=aspiration"]),
    "all": ("asp,null,order", 3, []),
}
KEEP = ("tot", "q", "incl.", "excl.", "failedPasses", "nullSkipped", "oracleUsed", "score.", "cut.pos.", "same")
DEPTHS = json.load(open("lab/depths.json"))


def task(t):
    name, i, fen, ev = t
    d, tot1 = DEPTHS["%s|%d|%s" % (name, i, ev)]
    rec = {"set": name, "i": i, "ev": ev, "D": d, "tot1": tot1, "v": {}}
    try:
        for v, (oracle, passes, jvm) in VARIANTS.items():
            e = Engine("lab-jars/cand.jar", ev, "-Xmx2200m", "-Dlab.trace=true", "-Dlab.oracle=" + oracle, *jvm)
            out = rec["v"][v] = []
            for k in range(passes):
                r = e.go(fen, "depth %d" % d)
                tr = json.loads([l for l in r if l.startswith("info string trace ")][-1][len("info string trace "):])
                p = {key: val for key, val in tr.items() if key.startswith(KEEP)}
                p["best"] = lines(r)[-1].split()[1]
                out.append(p)
            e.close()
        if name == "bench31" and i == 0:  # the one position whose lines differed
            base = Engine("lab-jars/base.jar", ev, "-Xmx600m")
            cand = Engine("lab-jars/cand.jar", ev, "-Xmx600m")
            rec["base0"] = lines(base.go(fen, "depth %d" % d))
            rec["cand0"] = lines(cand.go(fen, "depth %d" % d))
            rec["base0b"] = lines(base.go(fen, "depth %d" % d))
            base.close(); cand.close()
    except Exception as ex:
        rec["error"] = repr(ex)[:300]
    return rec


if __name__ == "__main__":
    shard, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    tasks = []
    for name in ("bench31", "middle40"):
        fens = [f for f in open("lab/%s.fens" % name).read().split("\n") if f.strip()]
        tasks += [(name, i, f, ev) for i, f in enumerate(fens) for ev in ("classical", "nnue")]
    with Pool(4) as pool, open(out, "w") as o:
        for rec in pool.imap_unordered(task, tasks[shard::n], chunksize=1):
            o.write(json.dumps(rec, separators=(",", ":")) + "\n"); o.flush()
            print(rec["set"], rec["i"], rec["ev"], rec.get("error", ""),
                  {v: [p["tot"] for p in ps] for v, ps in rec["v"].items()}, rec["tot1"], flush=True)
