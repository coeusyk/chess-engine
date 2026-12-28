# python3 compare.py DIR   parity, and every row against the same row of the match builds (qualification-20261226/requal)
import glob, json, sys
from pathlib import Path
E = Path(sys.argv[1]); O = E.parent.parent / "qualification-20261226/requal"
nodes = lambda d: sum(r["nodes"] for r in d)
def rows(d, b, ev): return {r["id"]: r for f in glob.glob(str(d / f"tactics/{b}-{ev}-*.jsonl")) for r in map(json.loads, open(f))}
same = lambda a, b: all(a.get(k) == b.get(k) for k in ("kind", "value", "bestmove", "depth", "nodes", "pv"))
found = lambda r: r["mate"] is not None and r["kind"] == "mate" and r["value"] > 0
ok = True
for ev in ("classical", "nnue"):
    s, o = ({k: json.load(open(d / f"parity/{k}-{ev}.json")) for k in ("base", "lq-off", "lq-on")} for d in (E, O))
    eq = lambda a, b: sum(x["lines"] == y["lines"] for x, y in zip(a, b))
    for name, a, b in (("lq-off equals develop", s["lq-off"], s["base"]), ("base equals match build", s["base"], o["base"]), ("lq-on equals match build", s["lq-on"], o["lq-on"])):
        n = eq(a, b); ok &= n == len(a) == len(b) == 31
        print(ev, name, n, "of", len(a), "nodes", nodes(a))
    base = rows(E, "base", ev)
    for b in ("base", "lq"):
        new, old = rows(E, b, ev), rows(O, b, ev)
        n = sum(i in old and same(r, old[i]) for i, r in new.items()); ok &= n == len(new) == len(old) == 1070
        print(ev, b, "positions", len(new), "mates found", sum(map(found, new.values())), "same as match build", n, "of", len(old),
              "lost", sum(found(base[i]) and not found(new[i]) for i in base), "gained", sum(found(new[i]) and not found(base[i]) for i in base),
              "illegal", sum(not r["legal"] for r in new.values()))
print("PASS" if ok else "FAIL"); sys.exit(not ok)
