"""Hindsight late-quiet pruning, and the share a quiescence table probe could answer.
   python3 lab/trace3.py SHARD NSHARDS OUT.jsonl
The variants of lab/trace2.py, replaced. "late" skips, at nodes searched in the pass before and outside the principal
variation, the quiets from index 4 on that never raised alpha there; "lateDeep" does so at depth 4 and above only."""
import json, sys
from multiprocessing import Pool
import trace2

NOASP = ["-Dvex.off=aspiration"]
trace2.VARIANTS = {
    "dev": ("order", 1, []),
    "late": ("late", 3, NOASP),
    "lateDeep": ("lateDeep", 3, NOASP),
    "orderLate": ("order,late", 3, NOASP),
    "lateAsp": ("late", 2, []),
}
trace2.KEEP = trace2.KEEP + ("lateSkipped", "overflow", "qx.", "q.")

if __name__ == "__main__":
    shard, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    tasks = []
    for name in ("bench31", "middle40"):
        fens = [f for f in open("lab/%s.fens" % name).read().split("\n") if f.strip()]
        tasks += [(name, i, f, ev) for i, f in enumerate(fens) for ev in ("classical", "nnue")]
    with Pool(4) as pool, open(out, "w") as o:
        for rec in pool.imap_unordered(trace2.task, tasks[shard::n], chunksize=1):
            rec.pop("base0", None), rec.pop("cand0", None), rec.pop("base0b", None)
            o.write(json.dumps(rec, separators=(",", ":")) + "\n"); o.flush()
            print(rec["set"], rec["i"], rec["ev"], rec.get("error", ""),
                  {v: [p["tot"] for p in ps] for v, ps in rec["v"].items()}, rec["tot1"], flush=True)
