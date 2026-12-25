"""Node clock simulation of TimeManager and the effort rule over the logged searches (plan.md and amendment 1).

Usage: python3 -I analysis.py <data dir> [childin]
Reads <data dir>/<evaluator>.*.out and <evaluator>.meta.tsv. With "childin" also writes child search inputs
for the static loss of changed moves (held out half, chosen cell).
"""
import glob
import random
import sys

from positions import limits

MATE_STOP = 100_000 - 128
EVALS = ("classical", "nnue")
GRID = [(t, f, d) for d in (6, 8) for t in (0.6, 0.7, 0.8, 0.9, 0.95) for f in (0.4, 0.6, 0.8)]
CS = [i / 200 for i in range(20, 321)]  # control factors 0.10 .. 1.60
# Added after the held out half was seen: (0.4, 2.0) applies the clamp of TimeManager.setStabilityScale to the scale
# (correction.py). None is the registered run.
SCALE_CLAMP = None


class Pos:
    def __init__(self, line, meta):
        f = line.rstrip("\n").split("\t")
        self.id, self.final = f[0], f[1]
        self.depths = []  # (d, cum, move, score, share)
        for r in f[3].split(";"):
            d, cum, move, score, best, total = r.split(",")
            self.depths.append((int(d), int(cum), move, int(score), int(best) / max(1, int(total))))
        self.moves = {}  # d -> [(cum, move, exact)]
        for r in f[4].split(";"):
            d, cum, move, exact = r.split(",")
            self.moves.setdefault(int(d), []).append((int(cum), move, exact == "1"))
        self.root_moves = sum(m != "-" for _, m, _ in self.moves.get(1, []))
        _, _, _, move_number, remaining, self.pgn_ms, self.pgn_depth = meta
        self.soft_ms, self.hard_ms = limits(int(remaining), 50, int(move_number))
        self.pgn_ms, self.pgn_depth = int(self.pgn_ms), int(self.pgn_depth)
        self.fen = None


def sim(p, k, c=1.0, c_hard=None, stab=True, rule=None):
    """(move, calls used, reported depth, censored). rule = (threshold, factor, min depth)."""
    soft = p.soft_ms * k * c
    hard = p.hard_ms * k * (c if c_hard is None else c_hard)
    best, used, depth, stable = None, 0, 0, 0
    for d, cum, move, score, share in p.depths:
        if cum > hard:
            return partial(p, d, hard, best, depth)
        used, depth, prev, best = cum, d, best, move
        scale = 1.0
        if stab and d >= 5:
            same = move == prev
            stable = stable + 1 if same else 0
            scale = 1.2 if not same else 0.75 if stable >= 3 else 0.85 if stable == 2 else 1.0
        if rule and d >= rule[2] and share >= rule[0]:
            scale *= rule[1]
        if SCALE_CLAMP:
            scale = max(SCALE_CLAMP[0], min(SCALE_CLAMP[1], scale))
        if used >= soft * scale or abs(score) >= MATE_STOP:
            return best, used, depth, False
    # The log ends here: the search that produced it was cut by its own budget in the next iteration.
    d = depth + 1
    if hard <= p.moves.get(d, [(0,)])[-1][0]:
        return partial(p, d, hard, best, depth)
    return best, used, depth, True


def partial(p, d, hard, best, depth):
    last = None
    for rec in p.moves.get(d, []):
        if rec[0] > hard:
            break
        last = rec
    if last and last[2] and last[1] != "-":
        return last[1], hard, d, False
    return best, hard, depth, False


def load(data, ev):
    meta = {}
    for line in open(f"{data}/{ev}.meta.tsv"):
        f = line.rstrip("\n").split("\t")
        meta[f[0]] = f
    fens = dict(line.rstrip("\n").split("\t") for line in open(f"{data}/{ev}.pos.tsv"))
    out = []
    for path in sorted(glob.glob(f"{data}/{ev}.[0-9]*.out")):
        for line in open(path):
            p = Pos(line, meta[line.split("\t", 1)[0]])
            p.fen = fens[p.id]
            if p.root_moves >= 2:
                out.append(p)
    out.sort(key=lambda p: int(p.id.split("-")[1]))
    return out


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def calibrate(fit):
    target = mean(p.pgn_depth for p in fit)
    lo, hi = 50.0, 30000.0
    for _ in range(30):
        mid = (lo * hi) ** 0.5
        if mean(sim(p, mid)[2] for p in fit) < target:
            lo = mid
        else:
            hi = mid
    return lo


class Half:
    """One half of one evaluator at one clock constant, with the control curves."""

    def __init__(self, ps, k, which=("U", "S", "Ssoft")):
        self.ps, self.k = ps, k
        self.ref = [sim(p, k, stab=False)[0] for p in ps]
        cur = [sim(p, k) for p in ps]
        self.cur_used = mean(r[1] for r in cur)
        self.censored = sum(r[3] for r in cur)
        self.cur_changed = [r[0] != m for r, m in zip(cur, self.ref)]
        self.cur_agree = mean(r[0] == p.final for r, p in zip(cur, ps))
        self.curves = {}
        for arm in which:
            curve = []
            for c in CS:
                if arm == "U":
                    res = [sim(p, k, c, stab=False) for p in ps]
                elif arm == "S":
                    res = [sim(p, k, c) for p in ps]
                else:
                    res = [sim(p, k, c, 1.0) for p in ps]
                curve.append((mean(r[1] for r in res), c, [r[0] != m for r, m in zip(res, self.ref)],
                              [r[0] for r in res], mean(r[0] == p.final for r, p in zip(res, ps))))
            self.curves[arm] = curve

    def at(self, arm, budget):
        """Control at the same mean calls: per position changed indicator, factor c, moves, agreement."""
        curve = self.curves[arm]
        hi = next((i for i, x in enumerate(curve) if x[0] >= budget), None)
        if hi is None or hi == 0:
            raise ValueError(f"budget outside the {arm} curve")
        a, b = curve[hi - 1], curve[hi]
        w = (budget - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 1.0
        near = a if w < 0.5 else b
        return ([(1 - w) * x + w * y for x, y in zip(a[2], b[2])], a[1] + w * (b[1] - a[1]), near[3],
                (1 - w) * a[4] + w * b[4])

    def evaluate(self, rule):
        res = [sim(p, self.k, rule=rule) for p in self.ps]
        used = mean(r[1] for r in res)
        e = {"saving": 1 - used / self.cur_used, "used": used,
             "E": [r[0] != m for r, m in zip(res, self.ref)], "moves": [r[0] for r in res],
             "agree": mean(r[0] == p.final for r, p in zip(res, self.ps)),
             "censored": sum(r[3] for r in res)}
        for arm in self.curves:
            e[arm], e["c" + arm], e["moves" + arm], e["agree" + arm] = self.at(arm, used)
        return e


def pc(xs):
    return 100 * mean(xs)


def bootstrap_low(diffs_by_eval, n=10000, seed=1):
    """One sided 95 percent lower bound of the pooled mean paired difference, resampling within evaluator."""
    rng = random.Random(seed)
    total = sum(len(d) for d in diffs_by_eval)
    means = sorted(sum(sum(rng.choices(d, k=len(d))) for d in diffs_by_eval) / total for _ in range(n))
    return means[n // 20]


def predictivity(ps, k):
    bins = {}
    pairs = []
    stab = {}
    for p in ps:
        ref = sim(p, k, stab=False)[0]
        prev, stable = None, 0
        for d, cum, move, score, share in p.depths:
            if d >= 5:
                stable = stable + 1 if move == prev else 0
            prev = move
            if d >= 6 and cum <= p.soft_ms * k * 1.2:
                b = min(int(share * 10), 9) if share < 0.95 else 10
                row = bins.setdefault(b, [0, 0, 0])
                row[0] += 1
                row[1] += move == ref
                row[2] += move == p.final
                s = stab.setdefault((min(stable, 3), share >= 0.8), [0, 0])
                s[0] += 1
                s[1] += move == ref
                pairs.append((share, move == ref))
    pairs.sort()
    pos = sum(y for _, y in pairs)
    neg = len(pairs) - pos
    rank_sum = sum(i + 1 for i, (_, y) in enumerate(pairs) if y)
    print(f"  iterations d>=6 near a stop decision: {len(pairs)}; AUC of share for 'same as full budget move' "
          f"{(rank_sum - pos * (pos + 1) / 2) / (pos * neg):.3f}")
    for b in sorted(bins):
        n, r, f = bins[b]
        name = "0.95-1.00" if b == 10 else f"{b / 10:.1f}-{min(b / 10 + .1, .95):.2f}"
        print(f"    share {name}: n={n:5d} same as full budget {r / n:.1%}, same as 1M call move {f / n:.1%}")
    for s in range(4):
        cells = [stab.get((s, hi), [0, 0]) for hi in (False, True)]
        print(f"    stability count {s}{'+' if s == 3 else ' '}: same as full budget, share<0.8 "
              f"{cells[0][1] / max(1, cells[0][0]):.1%} (n={cells[0][0]}), share>=0.8 "
              f"{cells[1][1] / max(1, cells[1][0]):.1%} (n={cells[1][0]})")


def report(e, half, label):
    line = (f"  {label}: saves {e['saving']:.1%} of current calls; changed vs full budget: E {pc(e['E']):.2f}%")
    for arm in half.curves:
        line += f", {arm}(c={e['c' + arm]:.3f}) {pc(e[arm]):.2f}%"
    line += f"; current rule {pc(half.cur_changed):.2f}%"
    print(line)
    print("    agreement with the 1M call move: E {:.2%}, current {:.2%}, ".format(e["agree"], half.cur_agree)
          + ", ".join(f"{a} {e['agree' + a]:.2%}" for a in half.curves))


def main(data, childin, describe=False):
    sets, fit_halves, ks = {}, {}, {}
    for ev in EVALS:
        ps = load(data, ev)
        fit = [p for p in ps if int(p.id.split("-")[1]) % 2 == 0]
        held = [p for p in ps if int(p.id.split("-")[1]) % 2 == 1]
        ks[ev] = calibrate(fit)
        sets[ev] = (fit, held)
        if not describe:
            fit_halves[ev] = Half(fit, ks[ev], ("U", "S"))
        cur = [sim(p, ks[ev]) for p in fit]
        ref = [sim(p, ks[ev], stab=False)[0] for p in fit]
        hard_hit = mean(r[1] >= p.hard_ms * ks[ev] for r, p in zip(cur, fit))
        print(f"== {ev}: {len(fit)} fit, {len(held)} held out; k={ks[ev]:.0f} calls/ms; mean depth sim "
              f"{mean(r[2] for r in cur):.2f} pgn {mean(p.pgn_depth for p in fit):.2f}; used/soft "
              f"{sum(r[1] for r in cur) / sum(p.soft_ms * ks[ev] for p in fit):.3f}; hard limit reached "
              f"{hard_hit:.1%}; censored {sum(r[3] for r in cur)}; changed by the current rule "
              f"{pc([r[0] != m for r, m in zip(cur, ref)]):.2f}%")
        tail, total, cut = 0.0, 0.0, 0
        for p, r in zip(fit, cur):
            done = max((cum for _, cum, *_ in p.depths if cum <= r[1]), default=0)
            tail += r[1] - done
            total += r[1]
            cut += r[1] > done
        print(f"   unfinished last iteration: {cut / len(fit):.1%} of moves, {tail / total:.1%} of all calls, "
              f"{tail / max(1, sum(r[1] for p, r in zip(fit, cur) if r[1] >= p.hard_ms * ks[ev])):.1%} "
              f"of the calls of cut moves")
        print(" predictivity (fit half):")
        predictivity(fit, ks[ev])

    if describe:
        return
    results = []
    for rule in GRID:
        es = {ev: fit_halves[ev].evaluate(rule) for ev in EVALS}
        margin = min(min(pc(e["U"]), pc(e["S"])) - pc(e["E"]) for e in es.values())
        results.append((margin, min(e["saving"] for e in es.values()), rule, es))
    print("== fit grid (margin = min over evaluators of min(U,S) - E, percentage points)")
    for margin, saving, rule, es in results:
        print(f"  T={rule[0]:.2f} F={rule[1]:.1f} D={rule[2]}: margin {margin:+.2f}, saving "
              + " / ".join(f"{es[ev]['saving']:.1%}" for ev in EVALS) + ", E "
              + " / ".join(f"{pc(es[ev]['E']):.2f}" for ev in EVALS) + ", U "
              + " / ".join(f"{pc(es[ev]['U']):.2f}" for ev in EVALS) + ", S "
              + " / ".join(f"{pc(es[ev]['S']):.2f}" for ev in EVALS))
    eligible = [r for r in results if r[1] >= 0.05]
    if not eligible:
        print("no cell saves 5 percent with both evaluators: DROP")
        return
    best = max(eligible, key=lambda r: r[0])
    rule = best[2]
    print(f"== chosen cell T={rule[0]} F={rule[1]} D={rule[2]} (fit margin {best[0]:+.2f})")

    diffs = {a: [] for a in ("U", "S", "Ssoft")}
    passes = True
    child = []
    for ev in EVALS:
        fit, held = sets[ev]
        half = Half(held, ks[ev])
        e = half.evaluate(rule)
        report(e, half, f"HELD OUT {ev}")
        for arm in diffs:
            diffs[arm].append([x - y for x, y in zip(e[arm], e["E"])])
        passes &= e["saving"] >= 0.05 and pc(e["E"]) < pc(e["U"]) and pc(e["E"]) < pc(e["S"])
        if childin:
            for i, p in enumerate(held):
                arms = {"E": e["moves"][i], "U": e["movesU"][i], "S": e["movesS"][i]}
                if any(m != half.ref[i] for m in arms.values()):
                    for m in {half.ref[i], *arms.values()}:
                        child.append((ev, p.id, p.fen, m, half.ref[i], arms))
        for factor in (0.5, 2.0):
            other = Half(held, ks[ev] * factor, ("U", "S"))
            e2 = other.evaluate(rule)
            report(e2, other, f"sensitivity {ev} k x {factor} (censored {e2['censored']})")
    for arm, d in diffs.items():
        low = bootstrap_low(d)
        pooled = 100 * sum(map(sum, d)) / sum(map(len, d))
        print(f"  pooled {arm} - E: {pooled:+.2f} points, one sided 95% lower bound {100 * low:+.2f}")
        if arm != "Ssoft":
            passes &= low > 0
    print("DECISION:", "BUILD" if passes else "DROP")
    if childin:
        with open(f"{data}/child.map.tsv", "w") as mapping:
            for ev in EVALS:
                with open(f"{data}/child.{ev}.in", "w") as out:
                    for c_ev, pid, fen, move, ref, arms in child:
                        if c_ev == ev:
                            out.write(f"{pid}\t{fen}\t{move}\n")
                            mapping.write("\t".join((ev, pid, move, ref, arms["E"], arms["U"], arms["S"])) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] == ["childin"], sys.argv[2:] == ["describe"])
