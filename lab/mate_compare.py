"""Known-mate screen of develop against the candidate, then the 10,000,000 node repeat of every mate in 3 or less
that one of them found and the other did not.
   python3 mate_compare.py classical|nnue NETWORK"""
import glob
import importlib.util
import json
import math
import sys

ev, network = sys.argv[1:3]
spec = importlib.util.spec_from_file_location(
    "step1", "docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
net = network if ev == "nnue" else None

res = {}
for build in ("base", "feat"):
    rows = [json.loads(line) for name in sorted(glob.glob(f"lab-out/mates-{ev}-{build}-*.jsonl")) for line in open(name)]
    res[build] = {r["id"]: r for r in rows}
    bad = [r for r in rows if "error" in r or not r.get("legal", True) or r.get("pv_check") == "wrong" or r.get("desync")]
    mates = [r for r in rows if r.get("mate")]
    print(ev, build, "positions", len(rows), "known mates", len(mates), "found", sum(m.found(r) for r in mates),
          "mate lines verified", sum(r.get("pv_check") == "verified" for r in rows),
          "truncated", sum(r.get("pv_check") == "truncated" for r in rows),
          "bm solved", sum(r.get("bestmove") is not None and r.get("bm") is not None and
                           m.chess.Board(r["fen"]).san(m.chess.Move.from_uci(r["bestmove"])).rstrip("+#")
                           in [x.rstrip("+#") for x in r["bm"]] for r in rows if r.get("bm") and r.get("legal")),
          "of", sum(bool(r.get("bm")) for r in rows), "defects", len(bad))
    for r in bad:
        print(ev, build, "DEFECT", r["id"], r["fen"], r.get("error"), r.get("pv_check"), r.get("legal"), r.get("desync"))
base, feat = res["base"], res["feat"]
assert base.keys() == feat.keys() and len(base) >= 1000
ids = sorted(i for i in base if base[i].get("mate"))
lost = [i for i in ids if m.found(base[i]) and not m.found(feat[i])]
gained = [i for i in ids if m.found(feat[i]) and not m.found(base[i])]
n, k = len(lost) + len(gained), min(len(lost), len(gained))
p = min(1.0, 2 * sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n) if n else 1.0
print(ev, "lost", len(lost), "gained", len(gained), "exact paired sign test p %.4f" % p)
both = [i for i in ids if m.found(base[i]) and m.found(feat[i])]
print(ev, "both found", len(both), "other mate distance", sum(base[i]["value"] != feat[i]["value"] for i in both),
      "shorter", sum(feat[i]["value"] < base[i]["value"] for i in both),
      "longer", sum(feat[i]["value"] > base[i]["value"] for i in both),
      "other depth", sum(base[i]["depth"] != feat[i]["depth"] for i in both),
      "other first move", sum(base[i]["bestmove"] != feat[i]["bestmove"] for i in both))
show = lambda r: f"{r['kind']} {r['value']} depth {r['depth']} move {r['bestmove']}"
for label, group in (("LOST", lost), ("GAINED", gained)):
    for i in group:
        print(ev, label, i, "mate", base[i]["mate"], "| develop", show(base[i]), "| candidate", show(feat[i]), "|", base[i]["fen"])

short = [i for i in lost + gained if base[i]["mate"] <= 3]
print(ev, "mates in 3 or less lost or gained:", len(short))
with open(f"lab-out/repeat-{ev}.jsonl", "w") as f:
    for build in ("base", "feat"):
        if not short:
            break
        engine = m.Engine(f"lab-jars/{build}.jar", net)
        for i in short:
            engine.send("ucinewgame")
            r = engine.search(base[i]["fen"], None, "go nodes 10000000 movetime 120000", 180)
            r.update(id=i, fen=base[i]["fen"], mate=base[i]["mate"], build=build)
            r["pv_check"] = m.check_pv(base[i]["fen"], r)
            f.write(json.dumps(r) + "\n")
            print(ev, "REPEAT", build, i, "mate", base[i]["mate"], "|", show(r), r["pv_check"], "| pv", " ".join(r["pv"]))
        engine.close()
