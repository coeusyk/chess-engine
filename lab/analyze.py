"""Summaries of one shard. Ratios are geometric means over positions; intervals are a bootstrap over positions.
   python3 analyze.py parity | tree EVAL DEPTH | prune EVAL NAME... | consist"""
import glob, json, math, os, random, statistics as st, sys

T = "lab-out/t/"


def load(path):
    return [json.loads(l) for l in open(path)]


def boot(values, f=st.fmean, reps=int(os.environ.get("LAB_REPS", "2000"))):
    r = random.Random(7)
    n = len(values)
    s = sorted(f([values[r.randrange(n)] for _ in range(n)]) for _ in range(reps))
    return f(values), s[int(0.025 * reps)], s[int(0.975 * reps)]


def gm(logs):
    m, lo, hi = boot(logs)
    return math.exp(m), math.exp(lo), math.exp(hi)


def parity():
    for ev in ("classical", "nnue"):
        a, b = (json.load(open(f"lab-out/sig-{ev}-{j}.json")) for j in ("base", "cand"))
        h = load(T + ev + "-harness.jsonl")
        print(ev, "cand lines identical to develop", sum(x["lines"] == y["lines"] for x, y in zip(a, b)), "of", len(a),
              "| harness reported nodes identical to develop UCI", sum(x["nodes"] == y["rep"] for x, y in zip(a, h)),
              "of", len(a), "| nodes", sum(x["nodes"] for x in a), sum(y["rep"] for y in h),
              "| calls", sum(y["calls"] for y in h), "made", sum(y["made"] for y in h))


def rate(rows, a, b):
    s = sum(r[b] for r in rows)
    return sum(r[a] for r in rows) / s if s else float("nan")


def pooled(rows):
    """Per position rates, averaged, so that a few big trees do not decide."""
    fm = st.fmean(r["fmc"] / r["bc"] for r in rows if r["bc"])
    lm = st.fmean([r["lmrr"] / r["lmr"] for r in rows if r["lmr"]] or [0.0])
    pv = st.fmean(r["pvsr"] / r["ab"] for r in rows if r["ab"])
    asp = st.fmean(r["asp"] for r in rows)
    hz = st.fmean(r["hz"] / r["hzn"] for r in rows if r["hzn"])
    q = st.fmean(r["q"] / r["calls"] for r in rows)
    return fm, lm, pv, asp, hz, q


def tree(ev, depth):
    runs = {p[len(T) + len(ev) + 1:-6]: load(p) for p in sorted(glob.glob(f"{T}{ev}-*.jsonl"))}
    base = runs["base"]
    groups = {}
    for name in runs:
        g = name[:name.rindex("s")] if name[0] in "np" and name[-2:] in ("s1", "s2") else name
        groups.setdefault(g, []).append(name)
    calls = [r["calls"] for r in base]
    ratios = {k: [r["calls"] / r[k] for r in base] for k in ("rep", "made")}
    print(f"\n=== {ev} depth {depth}, {len(base)} positions ===")
    print("base: calls sum %d, geomean %.0f, made sum %d, reported sum %d, q share %.3f" % (
        sum(calls), math.exp(st.fmean(map(math.log, calls))), sum(r["made"] for r in base),
        sum(r["rep"] for r in base), pooled(base)[5]))
    for k, v in ratios.items():
        print("base: calls/%s per position: geomean %.2f, min %.2f, median %.2f, max %.2f; ratio of sums %.2f" % (
            k, math.exp(st.fmean(map(math.log, v))), min(v), st.median(v), max(v),
            sum(calls) / sum(r[k] for r in base)))
    print("config | calls ratio [95%%] | made ratio | reported ratio | first-move cut | lmr re-search | pvs re/ab | asp fails "
          "| horizon ply | q share | best same | median abs score diff | calls ratio at d8,d10,d%d" % depth)
    order = sorted(groups, key=lambda g: (not g.startswith("base"), g[0], len(g), g))
    for g in order:
        names = groups[g]
        out = {}
        for k in ("calls", "made", "rep"):
            logs = [st.fmean(math.log(runs[n][i][k] / base[i][k]) for n in names) for i in range(len(base))]
            out[k] = gm(logs)
        rows = [r for n in names for r in runs[n]]
        fm, lm, pv, asp, hz, q = pooled(rows)
        same = st.fmean(runs[n][i]["best"] == base[i]["best"] for n in names for i in range(len(base)))
        sd = st.median(abs(runs[n][i]["score"] - base[i]["score"]) for n in names for i in range(len(base))
                       if abs(base[i]["score"]) < 20000 and abs(runs[n][i]["score"]) < 20000)
        by = []
        for d in (8, 10, depth):
            by.append(math.exp(st.fmean(math.log(runs[n][i]["cd"][d - 1] / base[i]["cd"][d - 1])
                                        for n in names for i in range(len(base))
                                        if runs[n][i]["cd"][d - 1] and base[i]["cd"][d - 1])))
        print("%s | %.3f [%.3f, %.3f] | %.3f | %.3f [%.3f, %.3f] | %.3f | %.4f | %.4f | %.2f | %.2f | %.3f | %.2f | %d | %s" % (
            (g,) + out["calls"] + (out["made"][0],) + out["rep"] + (fm, lm, pv, asp, hz, q, same, sd,
                                                                    ",".join("%.3f" % x for x in by))))


HIGH = {"rfp", "nmp", "ctl_high"}
LOW = {"razor", "ctl_low"}


def violation(rule, alpha, beta, score):
    if rule in HIGH:
        return score < beta, max(0, min(500, beta - score))
    bound = alpha
    return score > bound, max(0, min(500, score - bound))


def margin(rule, alpha, beta, ev):
    return ev - beta if rule in HIGH else alpha - ev


def prune(ev, names):
    rules = ["rfp", "razor", "nmp", "fut", "lmp", "see", "lmr", "ctl_move", "ctl_high", "ctl_low"]
    for name in names:
        rows = []
        for l in open(f"{T}{ev}-{name}.verified"):
            f = l.rstrip("\n").split("\t")
            pos, rule = int(f[0]), f[1]
            d, a, b, e, w, s = int(f[2]), int(f[3]), int(f[4]), int(f[5]), float(f[6]), int(f[7])
            full = None if f[8] == "na" else int(f[8])
            rows.append((pos, rule, d, a, b, e, w, s, full))
        print(f"\n=== pruning audit {ev} {name}, {len(rows)} samples ===")
        print("rule | samples | decisions | error rate, position mean [95%] | error rate over decisions | error d<=5 same "
              "search | error d<=5 full width | mean damage if wrong | by depth (decision weighted) | by margin bin <50,<100,<200,<400,400+")
        for rule in rules:
            sub = [r for r in rows if r[1] == rule]
            if not sub:
                continue
            per, total, wrong = {}, 0.0, 0.0
            dmg = []
            bd, bm = {}, {}
            low5 = [0.0, 0.0, 0.0]
            for pos, _, d, a, b, e, w, s, full in sub:
                v, m = violation(rule, a, b, s)
                p = per.setdefault(pos, [0.0, 0.0])
                p[0] += w * v
                p[1] += w
                total += w
                wrong += w * v
                if v:
                    dmg.append((w, m))
                x = bd.setdefault(d, [0.0, 0.0, 0])
                x[0] += w * v
                x[1] += w
                x[2] += 1
                g = margin(rule, a, b, e)
                k = 0 if g < 50 else 1 if g < 100 else 2 if g < 200 else 3 if g < 400 else 4
                y = bm.setdefault(k, [0.0, 0.0, 0])
                y[0] += w * v
                y[1] += w
                y[2] += 1
                if full is not None:
                    low5[0] += w * v
                    low5[1] += w * violation(rule, a, b, full)[0]
                    low5[2] += w
            mean, lo, hi = boot([p[0] / p[1] for p in per.values()])
            print("%s | %d | %d | %.4f [%.4f, %.4f] | %.4f | %.4f | %.4f | %.0f | %s | %s" % (
                rule, len(sub), total, mean, lo, hi, wrong / total,
                low5[0] / low5[2] if low5[2] else float("nan"), low5[1] / low5[2] if low5[2] else float("nan"),
                sum(w * m for w, m in dmg) / sum(w for w, _ in dmg) if dmg else 0,
                " ".join("%d:%.3f(%d)" % (d, x[0] / x[1], x[2]) for d, x in sorted(bd.items())),
                " ".join("%d:%.3f(%d)" % (k, y[0] / y[1], y[2]) for k, y in sorted(bm.items()))))


def consist():
    pairs, deep = {}, {}
    for l in open(T + "consist.tsv"):
        f = l.split("\t")
        (pairs if f[0] == "pair" else deep).setdefault(f[2], []).append((int(f[1]), int(f[3]), int(f[4])))
    print("\n=== static value consistency (same positions for both evaluators) ===")
    for ev, v in sorted(pairs.items()):
        d = [a + b for _, a, b in v if abs(a) < 2000 and abs(b) < 2000]
        med = st.median(d)
        mad = st.median(abs(x - med) for x in d)
        trimmed = sorted(d)[len(d) // 50: len(d) - len(d) // 50]
        print("%s parent+child after a quiet non-checking move: n %d, median %.0f, median abs deviation %.0f, "
              "SD (2%% trimmed each side) %.1f" % (ev, len(d), med, mad, st.pstdev(trimmed)))
        stat = [a for _, a, _ in v]
        print("   SD of static values over these positions %.0f" % st.pstdev([x for x in stat if abs(x) < 2000]))
    for ev, v in sorted(deep.items()):
        d = [b - a for _, a, b in v if abs(a) < 2000]
        med = st.median(d)
        trimmed = sorted(d)[len(d) // 50: len(d) - len(d) // 50]
        a = [x for _, x, y in v if abs(x) < 2000]
        b = [y for _, x, y in v if abs(x) < 2000]
        print("%s depth 6 score minus static: n %d, median %.0f, median abs deviation %.0f, SD trimmed %.1f, corr %.3f" % (
            ev, len(d), med, st.median(abs(x - med) for x in d), st.pstdev(trimmed), st.correlation(a, b)))


def mates(files):
    """Paired two sided sign test of every mate file against the base file of its evaluator and call budget."""
    data = {}
    for path in files:
        ev, rest = os.path.basename(path)[:-4].split("-", 1)
        name, calls = rest.rsplit("-", 1)
        data[(ev, int(calls), name)] = [int(l.split("\t")[2]) for l in open(path)]
    for (ev, calls, name), v in sorted(data.items()):
        base = data[(ev, calls, "base")]
        g = sum(1 for a, b in zip(base, v) if b and not a)
        l = sum(1 for a, b in zip(base, v) if a and not b)
        p = 1.0 if g + l == 0 else min(1.0, 2 * sum(math.comb(g + l, k) for k in range(min(g, l) + 1)) / 2 ** (g + l))
        print(f"{ev} {calls} {name}: {sum(v)} of {len(v)}, base {sum(base)}, gained {g} lost {l}, p {p:.2g}")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "parity":
        parity()
    elif mode == "tree":
        tree(sys.argv[2], int(sys.argv[3]))
    elif mode == "prune":
        prune(sys.argv[2], sys.argv[3:])
    elif mode == "mates":
        mates(sys.argv[2:])
    else:
        consist()
