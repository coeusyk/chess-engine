# python3 compare.py DIR   parity, and every screen row against the row of the build that was qualified before develop took #592
import glob, json, sys
from pathlib import Path
E = Path(sys.argv[1]); W = E.parent.parent
sigs = lambda p: json.load(open(p))
nodes = lambda d: sum(r["nodes"] for r in d)
def rows(pattern): return {r["id"]: r for f in glob.glob(str(pattern)) for r in map(json.loads, open(f))}
same = lambda a, b: all(a.get(k) == b.get(k) for k in ("kind", "value", "bestmove", "depth", "nodes", "pv"))
found = lambda r: r["mate"] is not None and r["kind"] == "mate" and r["value"] > 0
old_sig = {"base": W / "integration-20261226/588/final/parity-ref-{}.json", "lq-on": W / "integration-20261226/588/final/parity-on-{}.json", "iir-on": W / "qualification-20261226/nodetype/parity/on-{}.json"}
old_rows = {"base": W / "qualification-20261226/nodetype/tactics/base-{}-*.jsonl", "lq": W / "integration-20261226/588/tactics/*{}*.jsonl", "iir": W / "qualification-20261226/nodetype/tactics/cand-{}-*.jsonl"}
for ev in ("classical", "nnue"):
    s = {k: sigs(E / f"parity/{k}-{ev}.json") for k in ("base", "lq-off", "lq-on", "iir-off", "iir-on")}
    for k in ("lq-off", "iir-off"): print(ev, k, "equals develop", sum(a["lines"] == b["lines"] for a, b in zip(s[k], s["base"])), "of", len(s[k]), "nodes", nodes(s[k]))
    for k, p in old_sig.items(): o = sigs(str(p).format(ev)); print(ev, k, "equals its earlier build", sum(a["lines"] == b["lines"] for a, b in zip(s[k], o)), "of", len(o), "nodes", nodes(s[k]))
    base = rows(E / f"tactics/base-{ev}-*.jsonl")
    for b, p in old_rows.items():
        new = rows(E / f"tactics/{b}-{ev}-*.jsonl")
        old = {i: r for i, r in ((r["id"], r) for f in glob.glob(str(p).format(ev)) if b != "lq" or not Path(f).name.startswith(("base", "develop")) for r in map(json.loads, open(f)))}
        print(ev, b, "positions", len(new), "mates found", sum(map(found, new.values())), "same as its earlier build", sum(i in old and same(r, old[i]) for i, r in new.items()), "of", len(old),
              "lost", sum(found(base[i]) and not found(new[i]) for i in base), "gained", sum(found(new[i]) and not found(base[i]) for i in base), "illegal", sum(not r["legal"] for r in new.values()))
