"""Tables from the lab/trace3.py records.
   python3 lab/summarize3.py OUT.md FILE.jsonl..."""
import json, math, random, sys
from operator import itemgetter

B = 1000
CAP = 9_000_000
recs = [json.loads(l) for f in sys.argv[2:] for l in open(f)]
recs = [r for r in recs if (r["set"], r["i"]) != ("bench31", 0)]  # contaminated by the boot warm-up, see summarize.py
ok =[r for r in recs if "error" not in r]
out = open(sys.argv[1], "w")


def p(*a):
    print(*a, file=out)


random.seed(1)
CELLS = [(s, e) for s in ("bench31", "middle40") for e in ("classical", "nnue")]
cell = {c: sorted((r for r in ok if (r["set"], r["ev"]) == c), key=lambda r: r["i"]) for c in CELLS}
draws = {c: [itemgetter(*random.choices(range(len(v)), k=len(v))) for _ in range(B)] for c, v in cell.items()}


def ci(c, vals):
    logs = [math.log(x) for x in vals]
    v = sorted(math.exp(sum(d(logs)) / len(logs)) for d in draws[c])
    return "%.3f [%.3f, %.3f]" % (math.exp(sum(logs) / len(logs)), v[int(0.025 * B)], v[int(0.975 * B)])


def table(title, rows):
    p("\n### " + title + "\n\n| | " + " | ".join("%s %s" % c for c in CELLS) + " |")
    p("|---" * (len(CELLS) + 1) + "|")
    for name, f in rows:
        p("| %s | %s |" % (name, " | ".join(f(c) for c in CELLS)))


p("records %d, usable %d, errors %d" % (len(recs), len(ok), len(recs) - len(ok)))
p("develop pass equal in entries to the accounting run: %d of %d" % (sum(r["v"]["dev"][0]["tot"] == r["tot1"] for r in ok), len(ok)))
for v in ("late", "lateDeep", "orderLate", "lateAsp"):
    n = sum(any(x["tot"] >= CAP for x in r["v"][v]) for r in ok)
    if n:
        p("variant %s: %d positions passed the recorder's cap and are counted at the cap" % (v, n))


def row(v, k, base=None):
    def f(c):
        return ci(c, [r["v"][v][k]["tot"] / (r["tot1"] if base is None else r["v"][base[0]][base[1]]["tot"]) for r in cell[c]])
    return f


table("Entries to the same depth, as a ratio (1 - ratio is the measured saving)", [
    ("late quiets, depth 4+, pass 2 / pass 1 (aspiration off)", row("lateDeep", 1, ("lateDeep", 0))),
    ("late quiets, depth 4+, pass 3 / pass 1", row("lateDeep", 2, ("lateDeep", 0))),
    ("late quiets, all depths, pass 2 / pass 1", row("late", 1, ("late", 0))),
    ("late quiets, all depths, pass 3 / pass 1", row("late", 2, ("late", 0))),
    ("ordering + late quiets, pass 3 / pass 1", row("orderLate", 2, ("orderLate", 0))),
    ("late quiets, all depths, aspiration on, pass 2 / develop", row("lateAsp", 1)),
])


def mean(v, k, key):
    def f(c):
        vals = [r["v"][v][k].get(key, 0) / r["v"][v][k]["tot"] for r in cell[c]]
        return "%.1f" % (100 * sum(vals) / len(vals))
    return f


def same(v, k):
    return lambda c: "%d of %d" % (sum(r["v"][v][k]["best"] == r["v"][v][0]["best"] for r in cell[c]), len(cell[c]))


table("Same best move as the pass without the oracle", [(v, same(v, 2)) for v in ("lateDeep", "late", "orderLate")])


def score(v):
    def f(c):
        d = []
        for r in cell[c]:
            a, b = r["v"][v][0], r["v"][v][2]
            k = "score.%d" % r["D"]
            if k in a and k in b and abs(a[k]) < 20000:
                d.append(abs(a[k] - b[k]))
        d.sort()
        return "%d / %d" % (d[len(d) // 2], d[int(0.9 * (len(d) - 1))])
    return f


table("Score difference from the pass without the oracle, cp, median / 90%", [(v, score(v)) for v in ("lateDeep", "late")])


def gm_union(key):
    def f(c):
        vals = [1 - r["v"]["dev"][0].get(key, 0) / r["v"]["dev"][0]["tot"] for r in cell[c]]
        return "%.1f" % (100 * (1 - math.exp(sum(map(math.log, vals)) / len(vals))))
    return f


table("Quiescence table probe on develop's tree", [
    ("union share under quiescence nodes a table bound answers, avoid %", gm_union("incl.qtt")),
    ("the same, mean share %", mean("dev", 0, "incl.qtt"))])
table("Entries left after late-quiet hindsight pruning at all depths (late, pass 3): mean share (%)",
      [(k, mean("late", 2, k)) for k in ("excl.rest", "excl.order", "excl.nullfail", "excl.pvre", "incl.lateqLmr", "incl.lateqFull", "incl.allLate4")])
out.close()
