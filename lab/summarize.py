"""Tables from the lab/trace.py records.
   python3 lab/summarize.py OUT.md FILE.jsonl...
Shares are per position. "avoid" is 1 - geometric mean over positions of (1 - share), with a 95% bootstrap interval
over positions. "mean" is the arithmetic mean of the per-position share (the exclusive partition adds up to 100)."""
import json, math, random, sys
from operator import itemgetter

CLASS = ["asp", "order", "nullfail", "redrep", "pvre", "singNot", "singIs", "razorfail", "qrepeat", "lateqFull",
         "lateqLmr", "allLate4", "allLate12", "oldIter"]
DEPTHS = ["q", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"]
B = 1000

recs = [json.loads(l) for f in sys.argv[2:] for l in open(f)]
# The start position is left out: the engine's boot warm-up searches it first and the recorder's static oracle maps
# carried over from that search into the pass that should have been develop's.
recs = [r for r in recs if (r["set"], r["i"]) != ("bench31", 0)]
ok =[r for r in recs if "passes" in r and not r["passes"][0]["overflow"]]
out = open(sys.argv[1], "w")


def p(*a):
    print(*a, file=out)


random.seed(1)
CELLS = [(s, e) for s in ("bench31", "middle40") for e in ("classical", "nnue")]
cell = {c: sorted((r for r in ok if (r["set"], r["ev"]) == c), key=lambda r: r["i"]) for c in CELLS}
draws = {c: [itemgetter(*random.choices(range(len(v)), k=len(v))) for _ in range(B)] for c, v in cell.items() if len(v) > 1}


def gm(logs):
    return math.exp(sum(logs) / len(logs))


def ci(c, logs):
    v = sorted(math.exp(sum(d(logs)) / len(logs)) for d in draws[c])
    return gm(logs), v[int(0.025 * B)], v[int(0.975 * B)]


def pct(x):
    return "%.1f" % (100 * x)


def mean(c, key, den="tot", pas=0):
    v = [r["passes"][pas].get(key, 0) / r["passes"][pas][den] for r in cell[c]]
    return sum(v) / len(v)


def pooled(c, num, den, pas=0):
    d = sum(r["passes"][pas].get(den, 0) for r in cell[c])
    return sum(r["passes"][pas].get(num, 0) for r in cell[c]) / d if d else 0


def total(c, key, pas=0):
    return sum(r["passes"][pas].get(key, 0) for r in cell[c])


head = "| " + " | ".join("%s %s" % c for c in CELLS) + " |"
rule = "|---" * (len(CELLS) + 1) + "|"


def table(title, rows):
    p("\n### " + title + "\n\n| " + head)
    p(rule)
    for name, f in rows:
        p("| %s | %s |" % (name, " | ".join(f(c) for c in CELLS)))


p("records %d, usable %d, errors %d, overflow %d, pass 1 lines equal to develop %d" % (
    len(recs), len(ok), sum("error" in r for r in recs),
    sum(bool(r["passes"][0]["overflow"]) for r in recs if "passes" in r), sum(r["same"] for r in ok)))
for r in recs:
    if "error" in r or ("same" in r and not r["same"]):
        p("check:", r["set"], r["i"], r["ev"], r.get("error", "lines differ"))


def size(c):
    v = [r["passes"][0]["tot"] for r in cell[c]]
    d = sorted(r["D"] for r in cell[c])
    return "n=%d D %d/%d/%d entries gm %.2fM (%.2f to %.2f)" % (
        len(v), d[0], d[len(d) // 2], d[-1], gm([math.log(x) for x in v]) / 1e6, min(v) / 1e6, max(v) / 1e6)


table("Sample (depth min/median/max)", [("size", size),
      ("quiescence share mean", lambda c: pct(mean(c, "q")))])

KEYS = ["rest"] + CLASS[:9]
table("Exclusive partition, outermost cause, mean share of all entries (%)",
      [(k, lambda c, k=k: pct(mean(c, "excl." + k))) for k in KEYS])


def avoid(c, key):
    logs = [math.log(max(1e-9, 1 - r["passes"][0].get(key, 0) / r["passes"][0]["tot"])) for r in cell[c]]
    m, lo, hi = ci(c, logs)
    med = sorted(r["passes"][0].get(key, 0) / r["passes"][0]["tot"] for r in cell[c])
    return "%s [%s, %s] med %s" % (pct(1 - m), pct(1 - hi), pct(1 - lo), pct(med[len(med) // 2]))


table("Union share per class, avoid % [95% interval] median",
      [(k, lambda c, k=k: avoid(c, "incl." + k)) for k in CLASS] + [("all waste classes", lambda c: avoid(c, "waste"))])


def ratio(c, pas, key="tot"):
    logs = [math.log(r["passes"][pas][key] / r["passes"][0][key]) for r in cell[c]]
    return "%.3f [%.3f, %.3f]" % ci(c, logs)


table("Ordering oracle: entries to the same depth, ratio to pass 1",
      [("pass 2", lambda c: ratio(c, 1)), ("pass 3", lambda c: ratio(c, 2)),
       ("positions saving, pass 3", lambda c: "%d of %d" % (sum(r["passes"][2]["tot"] < r["passes"][0]["tot"] for r in cell[c]), len(cell[c]))),
       ("same best move pass 1 and 3", lambda c: "%d of %d" % (sum(r["best"][0] == r["best"][2] for r in cell[c]), len(cell[c])))] +
      [("cut at first move pass %d (%%)" % (k + 1), lambda c, k=k: pct(pooled(c, "cut.pos.0", "expected.cuts", k) if False else
        total(c, "cut.pos.0", k) / sum(total(c, "cut.pos." + q, k) for q in ("0", "1", "2", "3-4", "5-8", "9-16", "17+")))) for k in (0, 1, 2)] +
      [("order union pass %d (%%, mean)" % (k + 1), lambda c, k=k: pct(mean(c, "incl.order", pas=k))) for k in (0, 1, 2)] +
      [("asp union pass %d (%%, mean)" % (k + 1), lambda c, k=k: pct(mean(c, "incl.asp", pas=k))) for k in (0, 1, 2)])

table("All entries by expected node type and remaining depth, mean share (%)",
      [("%s d%s" % (t, d), lambda c, k="type.%s.d%s" % (t, d): pct(mean(c, k))) for t in ("PV", "CUT", "ALL") for d in DEPTHS])
table("All entries by remaining depth, mean share (%)",
      [("d" + d, lambda c, d=d: pct(sum(mean(c, "type.%s.d%s" % (t, d)) for t in ("PV", "CUT", "ALL")))) for d in DEPTHS])
table("Unmarked entries (rest) by remaining depth, mean share of all entries (%)",
      [("d" + d, lambda c, d=d: pct(sum(mean(c, "excl.rest.%s.d%s" % (t, d)) for t in ("PV", "CUT", "ALL")))) for d in DEPTHS])
for k in ("order", "nullfail", "redrep", "lateqLmr", "lateqFull", "singNot", "singIs", "pvre", "asp", "allLate4", "qrepeat"):
    table("%s: topmost subtrees by depth of the deciding node, mean share of all entries (%%), [subtrees, pooled mean size]" % k,
          [("d" + d, lambda c, d=d: "%s [%d, %.0f]" % (pct(mean(c, "top.%s.d%s" % (k, d))), total(c, "topn.%s.d%s" % (k, d)),
            total(c, "top.%s.d%s" % (k, d)) / max(1, total(c, "topn.%s.d%s" % (k, d))))) for d in DEPTHS + ["root"]])

keys = sorted({k for r in ok for k in r["passes"][0] if k.startswith("order.") and not k.startswith("order.cross")})
table("Ordering waste split (topmost), share of the ordering waste (%, pooled)",
      [(k[6:], lambda c, k=k: pct(total(c, k) / max(1, total(c, "order.tt.ttmove") + total(c, "order.tt.nott")))) for k in keys])
keys = sorted({k for r in ok for k in r["passes"][0] if k.startswith("order.cross")})
table("Ordering waste: table move by cutting kind by cut position, share of the ordering waste (%, pooled, over 2% anywhere)",
      [(k[12:], lambda c, k=k: pct(total(c, k) / max(1, total(c, "order.tt.ttmove") + total(c, "order.tt.nott"))))
       for k in keys if any(total(c, k) > 0.02 * (total(c, "order.tt.ttmove") + total(c, "order.tt.nott")) for c in CELLS)])

POS = ["0", "1", "2", "3-4", "5-8", "9-16", "17+"]
KIND = ["tt", "capture", "killer", "quiet", "promo"]
table("Cut nodes: position of the cutting move (%, pooled)",
      [(q, lambda c, q=q: pct(total(c, "cut.pos." + q) / sum(total(c, "cut.pos." + x) for x in POS))) for q in POS])
table("Cut nodes: kind of the cutting move (%, pooled)",
      [(q, lambda c, q=q: pct(total(c, "cut.kind." + q) / sum(total(c, "cut.kind." + x) for x in KIND))) for q in KIND])
table("Cut nodes: with and without a table move",
      [(t + " share of cut nodes", lambda c, t=t: pct(total(c, "cut.tt.%s.n" % t) / (total(c, "cut.tt.ttmove.n") + total(c, "cut.tt.nott.n")))) for t in ("ttmove", "nott")] +
      [(t + " cut at first", lambda c, t=t: pct(total(c, "cut.tt.%s.first" % t) / max(1, total(c, "cut.tt.%s.n" % t)))) for t in ("ttmove", "nott")])
table("Cut at first move by depth (%, pooled) [cut nodes]",
      [("d" + d, lambda c, d=d: "%s [%d]" % (pct(total(c, "cut.d%s.first" % d) / max(1, total(c, "cut.d%s.n" % d))), total(c, "cut.d%s.n" % d))) for d in DEPTHS[2:]])

table("Expected type against outcome, nodes that searched moves (%, pooled)",
      [("%s -> %s" % (t, o), lambda c, t=t, o=o: pct(total(c, "expected.%s.%s" % (t, o)) / max(1, sum(total(c, "expected.%s.%s" % (t, x)) for x in ("high", "low", "pv")))))
       for t in ("PV", "CUT", "ALL") for o in ("high", "low", "pv")])

table("Fail-low zero window nodes by depth: moves searched / legal, and nodes",
      [("d" + d, lambda c, d=d: "%.1f / %.1f [%d]" % (total(c, "node.low.d%s.searched" % d) / max(1, total(c, "node.low.d%s" % d)),
        total(c, "node.low.d%s.legal" % d) / max(1, total(c, "node.low.d%s" % d)), total(c, "node.low.d%s" % d))) for d in DEPTHS[2:]])

table("Expected-all parents: child subtrees by depth and move index, mean share of all entries (%)",
      [("d%s m%s" % (d, q), lambda c, k="allmi.d%s.m%s" % (d, q): pct(mean(c, k))) for d in DEPTHS[2:] for q in POS])

XS = ["moves", "horizon", "tt", "nullcut", "rfp", "razor", "draw", "terminal", "tb", "abort"]
table("alphaBeta entries by exit, share of alphaBeta entries (%, pooled)",
      [(x, lambda c, x=x: pct(sum(total(c, "x.%s.%s" % (t, x)) for t in ("PV", "CUT", "ALL")) / total(c, "ab"))) for x in XS])
table("alphaBeta exit by depth, share of the entries at that depth (%, pooled): moves / tt / nullcut / rfp",
      [("d" + d, lambda c, d=d: " / ".join(pct(total(c, "xd.d%s.%s" % (d, x)) / max(1, sum(total(c, "xd.d%s.%s" % (d, y)) for y in XS))) for x in ("moves", "tt", "nullcut", "rfp"))) for d in DEPTHS[2:]])

QX = ["standpat", "moves", "qnomove", "qdelta", "qcap", "draw", "abort"]
table("Quiescence entries, share of quiescence entries (%, pooled)",
      [(x, lambda c, x=x: pct(total(c, "qx." + x) / total(c, "q"))) for x in QX] +
      [(x, lambda c, x=x: pct(total(c, "q." + x) / total(c, "q"))) for x in ("leaf", "incheck", "fromHorizon", "repeat", "repeatLeaf")] +
      [("qrepeat union (saving of a perfect q table), mean share of all", lambda c: pct(mean(c, "incl.qrepeat")))])
table("Other counts, mean share of all entries (%)",
      [("horizon pass-through (alphaBeta at depth 0)", lambda c: pct(mean(c, "q.fromHorizon"))),
       ("failed aspiration passes per search", lambda c: "%.1f" % (total(c, "failedPasses") / len(cell[c])))])
out.close()
