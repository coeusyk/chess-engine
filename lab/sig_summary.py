"""Checks that the builds agree where they must, then compares the key on with the key off.
   python3 sig_summary.py classical|nnue"""
import json
import math
import random
import re
import sys

ev = sys.argv[1]
for s in ("bench31", "middle40"):
    d = {k: json.load(open(f"lab-out/sig-{ev}-{s}-{k}.json")) for k in ("base", "feat", "featoff", "cand", "candoff")}
    same = lambda a, b: sum(x["lines"] == y["lines"] for x, y in zip(d[a], d[b]))
    n = len(d["base"])
    checks = {"featoff=base": same("featoff", "base"), "candoff=base": same("candoff", "base"),
              "cand=feat": same("cand", "feat")}
    print(ev, s, "positions", n, "identity", checks)
    assert all(v == n for v in checks.values()), "identity failed"
    on, off = d["cand"], d["candoff"]
    entries = lambda r: r["lab"][0] + r["lab"][1]
    logs = [math.log(entries(a) / entries(b)) for a, b in zip(on, off)]
    rng = random.Random(1)
    boot = sorted(sum(rng.choices(logs, k=n)) / n for _ in range(10000))
    move = lambda r: r["lines"][-1].split()[1]
    score = lambda r: re.search(r" score (\S+ -?\d+)", r["lines"][-2]).group(1)
    changed = [i for i, (a, b) in enumerate(zip(on, off)) if a["lines"] != b["lines"]]
    print(ev, s, "entries on/off geometric mean %.4f (95%% %.4f to %.4f), ratio of sums %.4f" % (
        math.exp(sum(logs) / n), math.exp(boot[250]), math.exp(boot[9749]),
        sum(map(entries, on)) / sum(map(entries, off))))
    print(ev, s, "entries off", sum(map(entries, off)), "on", sum(map(entries, on)),
          "positions fewer", sum(x < -1e-12 for x in logs), "more", sum(x > 1e-12 for x in logs),
          "equal", sum(abs(x) <= 1e-12 for x in logs), "smallest %.3f largest %.3f" % (math.exp(min(logs)), math.exp(max(logs))))
    print(ev, s, "nodes off", sum(r["nodes"] for r in off), "on", sum(r["nodes"] for r in on), "changed positions", len(changed))
    for i in changed:
        a, b = on[i], off[i]
        if move(a) != move(b) or score(a) != score(b):
            print(ev, s, "position", i + 1, "off", move(b), score(b), "on", move(a), score(a), a["fen"])
    for k, r in (("on", on), ("off", off)):
        t = [sum(x["lab"][j] for x in r) for j in range(10)]
        e = t[0] + t[1]
        shares = sorted((x["lab"][3] / entries(x) for x in r), reverse=True)
        print(ev, s, "counts key", k, dict(zip("ab q ordered promo tt changed tried cut losing losingcut".split(), t)),
              "promo/entries %.6f changed/entries %.6f promo/ordered %.6f" % (t[3] / e, t[5] / e, t[3] / t[2]),
              "positions with any promo node", sum(x["lab"][3] > 0 for x in r), "with any order change",
              sum(x["lab"][5] > 0 for x in r), "largest per position shares", ["%.4f" % v for v in shares[:5]])
