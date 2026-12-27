"""Summary over all positions. python3 analyze.py DIR: reads every study-*.jsonl below it."""
import glob, json, math, random, sys

rows = [json.loads(l) for f in glob.glob(sys.argv[1] + "/**/study-*.jsonl", recursive=True) for l in open(f)]
random.seed(1)


def boot(values, stat, n=4000):
    k = len(values)
    s = sorted(stat([values[random.randrange(k)] for _ in range(k)]) for _ in range(n))
    return stat(values), s[int(0.025 * n)], s[int(0.975 * n)]


def mean(v):
    return sum(v) / len(v)


def fmt(t, scale=1.0, p=1):
    return "%.*f [%.*f, %.*f]" % (p, t[0] * scale, p, t[1] * scale, p, t[2] * scale)


groups = sorted({(r["budget"], r["ev"], r["hash"]) for r in rows})
for g in groups:
    R = [r for r in rows if (r["budget"], r["ev"], r["hash"]) == g]
    S = [r["stats"] for r in R]
    print("\n=== budget %d %s hash %d: positions %d, same tree %d, depth %d..%d, dropped %d" % (
        *g, len(R), sum(r.get("sameTree", False) for r in R), min(r["D"] for r in R), max(r["D"] for r in R),
        sum(s["dropped"] for s in S)))
    print("share of calls: alphaBeta %s quiescence %s" % (fmt(boot([s["ab"] / s["calls"] for s in S], mean), 100),
                                                          fmt(boot([s["qs"] / s["calls"] for s in S], mean), 100)))
    print("-- probed alphaBeta nodes (past draw and horizon returns), mean over positions of per position shares, percent")
    print("%-24s %-20s %-20s %-20s %-20s" % ("category", "of probed nodes", "of which would cut", "calls under repeat", "calls under would-cut"))
    cats = list(S[0]["main"])
    probed = [sum(sum(s["main"][c]["n"]) + sum(s["main"][c]["would"]) for c in cats) for s in S]
    for c in cats:
        n = [(sum(s["main"][c]["n"]) + sum(s["main"][c]["would"])) / p for s, p in zip(S, probed)]
        w = [sum(s["main"][c]["would"]) / p for s, p in zip(S, probed)]
        rs = [s["main"][c]["repSub"] / s["calls"] for s in S]
        ws = [s["main"][c]["wouldSub"] / s["calls"] for s in S]
        print("%-24s %-20s %-20s %-20s %-20s" % (c, fmt(boot(n, mean, 1000), 100, 2), fmt(boot(w, mean, 1000), 100, 2),
                                                 fmt(boot(rs, mean, 1000), 100, 2), fmt(boot(ws, mean, 1000), 100, 2)))
    rep = [c for c in cats if c.startswith("rep_")]
    print("probed nodes / alphaBeta entries", fmt(boot([p / s["ab"] for s, p in zip(S, probed)], mean), 100))
    print("repeats at >= depth that were searched again / alphaBeta entries",
          fmt(boot([sum(sum(s["main"][c]["n"]) + sum(s["main"][c]["would"]) for c in rep) / s["ab"] for s in S], mean), 100, 2))
    print("of those a perfect memory would have cut / alphaBeta entries",
          fmt(boot([sum(sum(s["main"][c]["would"]) for c in rep) / s["ab"] for s in S], mean), 100, 2))
    print("calls under outermost repeated nodes", fmt(boot([sum(s["main"][c]["repSub"] for c in rep) / s["calls"] for s in S], mean), 100))
    print("calls under outermost would-cut nodes", fmt(boot([sum(s["main"][c]["wouldSub"] for c in rep) / s["calls"] for s in S], mean), 100))
    print("static values: main evals with a table entry %s; all evals of a position already evaluated %s" % (
        fmt(boot([s["mainEvalTtHit"] / max(1, s["mainEvals"]) for s in S], mean), 100),
        fmt(boot([s["evalRepeat"] / max(1, s["evals"]) for s in S], mean), 100)))
    names = ["entries", "at the horizon", "table has entry", "table would cut", "main shadow would cut", "quiescence shadow would cut",
             "either shadow would cut", "seen in quiescence", "seen in main", "seen at all", "table would cut at horizon",
             "quiescence shadow only", "table would cut inside a would-cut subtree"]
    print("-- quiescence entries, percent of entries")
    for i in range(1, len(names)):
        print("  %-44s %s" % (names[i], fmt(boot([s["q"][i] / max(1, s["q"][0]) for s in S], mean, 1000), 100)))
    print("  calls under outermost table-would-cut quiescence nodes, percent of all calls", fmt(boot([s["qTtSub"] / s["calls"] for s in S], mean), 100))
    print("  calls under outermost shadow-would-cut quiescence nodes, percent of all calls", fmt(boot([s["qAnySub"] / s["calls"] for s in S], mean), 100))
    print("-- table move at nodes that reached the move loop (pooled over positions)")
    for k, kn in enumerate(["PV", "cut (non-PV fail high)", "all (non-PV fail low)"]):
        print(" " + kn)
        print("  depth   nodes  no-move%  meanCalls(no/with)  geoCalls(no/with)  firstMoveCut%(no/with)")
        for d in range(1, 13):
            n = [sum(s["tm"][k][d][h] for s in S) for h in (0, 1)]
            if n[0] + n[1] == 0:
                continue
            c = [sum(s["tmCalls"][k][d][h] for s in S) / max(1, n[h]) for h in (0, 1)]
            gm = [math.exp(sum(s["tmLog"][k][d][h] for s in S) / max(1, n[h])) for h in (0, 1)]
            fc = [100 * sum(s["tmFirst"][k][d][h] for s in S) / max(1, n[h]) for h in (0, 1)]
            share = boot([(s["tm"][k][d][0], s["tm"][k][d][0] + s["tm"][k][d][1]) for s in S],
                         lambda v: sum(a for a, _ in v) / max(1, sum(b for _, b in v)), 500)
            print("  %2d%s %8d  %s  %.0f / %.0f  %.0f / %.0f  %.0f / %.0f" % (
                d, "+" if d == 12 else " ", n[0] + n[1], fmt(share, 100), c[0], c[1], gm[0], gm[1], fc[0], fc[1]))
        tot = [sum(s["tm"][k][d][h] for s in S for d in range(13)) for h in (0, 1)]
        tc = [sum(s["tmCalls"][k][d][h] for s in S for d in range(13)) for h in (0, 1)]
        print("  all depths: nodes %d, without table move %.1f%%, mean calls %.1f without, %.1f with" % (
            sum(tot), 100 * tot[0] / max(1, sum(tot)), tc[0] / max(1, tot[0]), tc[1] / max(1, tot[1])))
    pv = [sum(s["pv"][i] for s in S) for i in range(5)]
    print("-- PV nodes: same best move as in an earlier iteration %s percent (%d of %d)" % (
        fmt(boot([(s["pv"][0], s["pv"][0] + s["pv"][1]) for s in S], lambda v: sum(a for a, _ in v) / max(1, sum(b for _, b in v))), 100),
        pv[0], pv[0] + pv[1]))
    t = pv[2] + pv[3] + pv[4]
    print("   table move is the final best %.1f%%, is not %.1f%%, no table move %.1f%% (%d nodes)" % (
        100 * pv[2] / t, 100 * pv[3] / t, 100 * pv[4] / t, t))
    print("-- aspiration (from depth 4): per depth, passes, failed low, failed high, full window, calls in failed passes / calls of all passes")
    A = [p for s in S for p in s["asp"]]
    for d in sorted({p[0] for p in A}):
        P = [p for p in A if p[0] == d]
        n0 = sum(1 for p in P if p[1] == 0) + sum(1 for p in P if p[1] == 3)
        print("  d%-3d iterations %3d passes %3d failLow %3d failHigh %3d full %3d wasted %.1f%%" % (
            d, n0, len(P), sum(p[1] == 1 for p in P), sum(p[1] == 2 for p in P), sum(p[1] == 3 for p in P),
            100 * sum(p[2] for p in P if p[1] in (1, 2)) / max(1, sum(p[2] for p in P))))
    print("  share of all calls spent in failed passes", fmt(boot([sum(p[2] for p in s["asp"] if p[1] in (1, 2)) / s["calls"] for s in S], mean), 100))
    if "tmb" in S[0]:
        print("-- non-PV nodes by the bound of the entry that gave the table move (pooled counts; intervals over positions)")
        print("  source       depth  nodes      failHigh%  firstMoveCut% of fail highs      mean calls")
        for code, cn in enumerate(["exact", "lower", "upper", "no move"]):
            for label, ds in (("1-3", range(1, 4)), ("4-6", range(4, 7)), ("7+", range(7, 13)), ("all", range(13))):
                t = [[sum(s["tmb"][code][d][i] for d in ds) for i in range(4)] for s in S]
                tot = [sum(x[i] for x in t) for i in range(4)]
                if tot[0] == 0:
                    continue
                fc = boot([(x[2], x[1]) for x in t], lambda v: sum(a for a, _ in v) / max(1, sum(b for _, b in v)), 500)
                print("  %-12s %-5s %10d  %5.1f  %-28s %.1f" % (cn, label, tot[0], 100 * tot[1] / tot[0], fmt(fc, 100), tot[3] / tot[0]))
        print("  PV nodes with an exact result: table move is the best move, by source bound:",
              ", ".join("%s %.1f%% of %d" % (cn, 100 * sum(s["pvb"][c][1] for s in S) / max(1, sum(s["pvb"][c][0] for s in S)),
                                             sum(s["pvb"][c][0] for s in S)) for c, cn in enumerate(["exact", "lower", "upper"])))
        u = [sum(s["upper"][i] for s in S) for i in range(3)]
        print("-- upper bound stores %d, entry already had a move %.1f%%, of those the move is replaced %.1f%%" % (
            u[0], 100 * u[1] / max(1, u[0]), 100 * u[2] / max(1, u[1])))
    print("-- counterfactuals: calls to the reference's depth, ratio to ref (geometric mean over positions, 95% bootstrap)")
    for v in R[0]["v"]:
        if v == "ref":
            continue
        P = [r for r in R if v in r["v"] and "ref" in r["v"]]
        line = "  %-12s calls %s  evals %s  total calls %.4f  positions below 1: %d of %d  same best %d" % (
            v,
            fmt(boot([math.log(r["v"][v]["calls"] / r["v"]["ref"]["calls"]) for r in P], lambda x: math.exp(mean(x))), 1, 4),
            fmt(boot([math.log(max(1, r["v"][v]["evals"]) / max(1, r["v"]["ref"]["evals"])) for r in P], lambda x: math.exp(mean(x))), 1, 4),
            sum(r["v"][v]["calls"] for r in P) / sum(r["v"]["ref"]["calls"] for r in P),
            sum(r["v"][v]["calls"] < r["v"]["ref"]["calls"] for r in P), len(P),
            sum(r["v"][v]["best"] == r["v"]["ref"]["best"] for r in P))
        print(line)
