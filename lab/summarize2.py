"""Tables from the lab/trace2.py records.
   python3 lab/summarize2.py OUT.md FILE.jsonl...
Ratios are geometric means over positions with a 95% bootstrap interval over positions."""
import json, math, random, sys
from operator import itemgetter

B = 1000
CAP = 9_000_000
recs = [json.loads(l) for f in sys.argv[2:] for l in open(f)]
recs = [r for r in recs if (r["set"], r["i"]) != ("bench31", 0)]  # contaminated by the boot warm-up, see summarize.py
ok =[r for r in recs if "error" not in r]  # a tree over the recorder's cap counts as CAP, a lower bound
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


p("records %d, usable %d, errors %d" % (len(recs), len(ok), sum("error" in r for r in recs)))
for v in ("asp", "null", "aspOrder", "noasp", "all"):
    n = sum(any(x["tot"] >= CAP for x in r["v"][v]) for r in ok)
    if n:
        p("variant %s: %d positions passed the recorder's cap of %d entries and are counted at the cap" % (v, n, CAP))
p("first pass of the asp variant equal in entries to the accounting run: %d of %d" %
  (sum(r["v"]["asp"][0]["tot"] == r["tot1"] for r in ok), len(ok)))
for r in recs:
    if "error" in r:
        p("error:", r["set"], r["i"], r["ev"], r["error"])
    if "base0" in r:
        p("position bench31 0 %s: develop equals instrumented build (both first search) %s, develop second search equals its first %s"
          % (r["ev"], r["base0"] == r["cand0"], r["base0"] == r["base0b"]))
        if r["base0"] != r["cand0"]:
            diff = [(a, b) for a, b in zip(r["base0"], r["cand0"]) if a != b]
            p("first difference:", diff[:1])


def row(v, k, base=None):
    def f(c):
        return ci(c, [r["v"][v][k]["tot"] / (r["tot1"] if base is None else r["v"][base[0]][base[1]]["tot"]) for r in cell[c]])
    return f


table("Entries to the same depth, as a ratio (1 - ratio is the measured saving)", [
    ("perfect window / develop", row("asp", 1)),
    ("no null move where it failed / develop", row("null", 1)),
    ("perfect window + known cut move first, pass 2 / develop", row("aspOrder", 1)),
    ("perfect window + known cut move first, pass 3 / develop", row("aspOrder", 2)),
    ("ordering on top of the perfect window (pass 3 / perfect window)", row("aspOrder", 2, ("asp", 1))),
    ("aspiration off / develop", row("noasp", 0)),
    ("ordering with aspiration off (pass 3 / pass 1)", row("noasp", 2, ("noasp", 0))),
    ("all three, pass 3 / develop", row("all", 2)),
])


def count(v, k):
    return lambda c: "%d of %d" % (sum(r["v"][v][k]["tot"] < r["tot1"] for r in cell[c]), len(cell[c]))


table("Positions with fewer entries than develop", [
    ("perfect window", count("asp", 1)), ("null oracle", count("null", 1)), ("window + ordering, pass 3", count("aspOrder", 2)),
    ("all three", count("all", 2))])


def same(v, k):
    return lambda c: "%d of %d" % (sum(r["v"][v][k]["best"] == r["v"]["asp"][0]["best"] for r in cell[c]), len(cell[c]))


table("Same best move as develop at the same depth", [
    ("perfect window", same("asp", 1)), ("null oracle", same("null", 1)), ("window + ordering, pass 3", same("aspOrder", 2)),
    ("aspiration off", same("noasp", 0)), ("all three", same("all", 2))])

table("Failed aspiration passes per search",
      [(n, lambda c, v=v, k=k: "%.2f" % (sum(r["v"][v][k].get("failedPasses", 0) for r in cell[c]) / len(cell[c])))
       for n, v, k in (("develop", "asp", 0), ("perfect window", "asp", 1), ("window + ordering, pass 3", "aspOrder", 2))])


def union(v, k, key):
    def f(c):
        vals = [r["v"][v][k].get(key, 0) / r["v"][v][k]["tot"] for r in cell[c]]
        return "%.1f" % (100 * sum(vals) / len(vals))
    return f


table("What is left with all three perfect mechanisms (all, pass 3): mean share of its entries (%)",
      [(k, union("all", 2, k)) for k in ("excl.rest", "excl.asp", "excl.order", "excl.nullfail", "excl.pvre", "excl.redrep",
                                         "excl.singNot", "excl.singIs", "incl.order", "incl.nullfail", "incl.lateqLmr",
                                         "incl.lateqFull", "incl.allLate4")])


def deltas(c, lag):
    v = []
    for r in cell[c]:
        s = r["v"]["asp"][0]
        v += [abs(s["score.%d" % d] - s["score.%d" % (d - lag)]) for d in range(4, r["D"] + 1)
              if "score.%d" % d in s and "score.%d" % (d - lag) in s and abs(s["score.%d" % d]) < 20000]
    return sorted(v)


def q(v, x):
    return v[int(x * (len(v) - 1))]


table("Score change that the aspiration window has to cover, depth 4 and above (cp)",
      [("to the previous depth: median / 75% / 90%", lambda c: "%d / %d / %d" % tuple(q(deltas(c, 1), x) for x in (.5, .75, .9))),
       ("to two depths back: median / 75% / 90%", lambda c: "%d / %d / %d" % tuple(q(deltas(c, 2), x) for x in (.5, .75, .9))),
       ("share of iterations outside 25 cp of the previous score (%)", lambda c: "%.0f" % (100 * sum(x >= 25 for x in deltas(c, 1)) / len(deltas(c, 1))))])
out.close()
