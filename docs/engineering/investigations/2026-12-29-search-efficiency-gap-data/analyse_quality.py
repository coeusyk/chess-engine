"""Q3 to Q7: python -I analyse_quality.py > quality.txt

Expected score e of the side that moved, by the judge, for the position after the played move. Loss = best judged move of the
position minus the played one. All comparisons are paired by position, bootstrap over positions, 4,000 draws, fixed seed.
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RNG = np.random.default_rng(20261229)
ids = [l.split("\t")[0] for l in (HERE / "corpus/quality.tsv").read_text().split("\n") if l]
index = {i: k for k, i in enumerate(ids)}
BOOT = RNG.integers(0, len(ids), (4000, len(ids)))
B = [10_000, 30_000, 100_000, 300_000]

choice = {}  # (arm, budget) -> move per position
for d in ("quality", "high", "knock", "switch", "sens", "putback"):
    for f in sorted((HERE / "runs" / d).glob("*.jsonl")):
        arm = f.stem.removesuffix("-1m")
        for line in f.open():
            r = json.loads(line)
            choice.setdefault((arm, r["budget"]), [None] * len(ids))[index[r["id"]]] = r["move"]


def load(name):
    e = {}
    f = HERE / f"judge/{name}.jsonl"
    if f.exists():
        for line in f.open():
            r = json.loads(line)
            if r["id"] in index:
                e[index[r["id"]], r["move"]] = r["e"]
    return e


JUDGES = {n: load(n) for n in ("sf18", "sf19")}


def values(judge, arm, budget):
    e, c = JUDGES[judge], choice.get((arm, budget))
    if c is None:
        return None
    v = np.array([np.nan if m is None else e.get((k, m), np.nan) for k, m in enumerate(c)])
    return v if np.isnan(v).mean() < 0.001 else None


def stat(d):
    d = np.where(np.isnan(d), 0, d)
    lo, hi = np.percentile(d[BOOT].mean(1), [2.5, 97.5])
    return d.mean(), lo, hi


def fmt(s, k=1000):
    return f"{s[0] * k:+.1f} [{s[1] * k:+.1f}, {s[2] * k:+.1f}]"


def main():
    print("All figures are thousandths of expected score per move unless said otherwise.\n")
    for j, e in JUDGES.items():
        if not e:
            continue
        best = np.full(len(ids), -1.0)
        for (k, _), v in e.items():
            best[k] = max(best[k], v)
        print(f"# Judge {j}: {len(e):,} pairs\n\n## Mean loss at equal moves\n\n| Arm | " + " | ".join(f"{b:,}" for b in B + [1_000_000]) + " |\n|---|---|---|---|---|---|")
        arms = ["sf19-own", "sf19-emp1", "vex-dev-sfnet", "c22k-emp1", "vex-dev-emp1", "vex-090-emp1", "vex-dev-classical", "vex-090-classical", "c22k-own"]
        for a in arms:
            v = [values(j, a, b) for b in B + [1_000_000]]
            print(f"| {a} | " + " | ".join("" if x is None else f"{1000 * np.nanmean(best - x):.1f}" for x in v) + " |")

        print("\n## Two by two: how much less is lost (positive = Stockfish 19's part is better)\n")
        print("| Budget | search, Empyrean I | search, SF network | search part | evaluator, Vex search | evaluator, SF search | evaluator part | interaction | whole gap |\n" + "|---" * 9 + "|")
        for b in B:
            q = [values(j, a, b) for a in ("sf19-own", "sf19-emp1", "vex-dev-sfnet", "vex-dev-emp1")]
            if any(x is None for x in q):
                continue
            ss, se, vs, ve = q
            print(f"| {b:,} | " + " | ".join(fmt(stat(d)) for d in (se - ve, ss - vs, ((se - ve) + (ss - vs)) / 2, vs - ve, ss - se, ((vs - ve) + (ss - se)) / 2, (ss - vs) - (se - ve), ss - ve)) + " |")
        print("\n## Other paired differences (first minus second, positive = first is better)\n\n| Pair | " + " | ".join(f"{b:,}" for b in B) + " |\n|---|---|---|---|---|")
        for x, y in (("vex-dev-classical", "vex-090-classical"), ("vex-dev-emp1", "vex-090-emp1"), ("vex-dev-emp1", "vex-dev-classical"),
                     ("vex-dev-emp1", "c22k-emp1"), ("vex-dev-classical", "c22k-own"), ("sf19-emp1", "c22k-emp1")):
            cells = []
            for b in B:
                u, v = values(j, x, b), values(j, y, b)
                cells.append("" if u is None or v is None else fmt(stat(u - v)))
            print(f"| {x} - {y} | " + " | ".join(cells) + " |")

        print("\n## Work factor: how many times the moves the second arm needs for the loss the first has\n\n| First over second | " + " | ".join(f"at {b:,}" for b in B) + " |\n|---|---|---|---|---|")
        for x, y in (("sf19-own", "vex-dev-emp1"), ("sf19-emp1", "vex-dev-emp1"), ("sf19-own", "vex-dev-sfnet"), ("vex-dev-sfnet", "vex-dev-emp1"),
                     ("vex-dev-emp1", "vex-dev-classical"), ("vex-dev-emp1", "vex-090-emp1"), ("vex-dev-classical", "vex-090-classical"),
                     ("vex-dev-classical", "c22k-own"), ("vex-dev-emp1", "c22k-emp1")):
            ys = [(b, values(j, y, b)) for b in B + [1_000_000]]
            ys = [(b, v) for b, v in ys if v is not None]
            cells = []
            for b in B:
                u = values(j, x, b)
                if u is None or not ys:
                    cells.append("")
                    continue
                draws = [factor(b, u, ys, None)] + [factor(b, u, ys, BOOT[n]) for n in range(1000)]
                lo, hi = np.percentile(draws[1:], [2.5, 97.5])
                top, low = ys[-1][0] / b, ys[0][0] / b
                f = lambda z: f">{top:.1f}" if z >= top * 0.999 else f"<{low:.2f}" if z <= low * 1.001 else f"{z:.2f}"
                cells.append(f"{f(draws[0])} [{f(lo)}, {f(hi)}]")
            print(f"| {x} over {y} | " + " | ".join(cells) + " |")

        for title, group, ref in (("Stockfish 19 with Empyrean I, one group replaced or removed: added loss", "ko-", "sf19-emp1"),
                                  ("Vex develop with Empyrean I, one rule off: added loss", "off-", "vex-dev-emp1"),
                                  ("Scale of the foreign evaluator: added loss", "x", None)):
            names = sorted({a for a, _ in choice if (a.startswith(group) if ref else a.endswith(("x0.7", "x1.4")))})
            if not names:
                continue
            print(f"\n## {title}\n\n| Arm | 100,000 | 300,000 | share of the search gap | share, 300,000 | same move, 100,000 |\n|---|---|---|---|---|---|")
            rows = []
            for a in names:
                r = ref or a.rsplit("-", 1)[0]
                cells, share = [], []
                for b in (100_000, 300_000):
                    u, v = values(j, a, b), values(j, r, b)
                    se, ve = values(j, "sf19-emp1", b), values(j, "vex-dev-emp1", b)
                    cells.append("" if u is None or v is None else fmt(stat(v - u)))
                    share.append("" if u is None or v is None else f"{np.nanmean(v - u) / np.nanmean(se - ve):.0%}")
                same = np.mean([p == q for p, q in zip(choice.get((a, 100_000), []), choice.get((r, 100_000), []))])
                rows.append(f"| {a} | {cells[0]} | {cells[1]} | {share[0]} | {share[1]} | {same:.0%} |")
            print("\n".join(rows))
        print("\n## The groups together (positive = first is better)\n\n| Pair | 100,000 | 300,000 |\n|---|---|---|")
        for x, y in (("sf19-emp1", "ko-all"), ("vex-dev-emp1", "ko-all"), ("but-lmrctx", "ko-all"), ("but-shallow", "ko-all"),
                     ("but-lmrctx", "vex-dev-emp1"), ("but-shallow", "vex-dev-emp1"), ("sf19-emp1", "but-lmrctx"), ("sf19-emp1", "but-shallow")):
            print(f"| {x} - {y} | " + " | ".join(fmt(stat(values(j, x, b) - values(j, y, b))) for b in (100_000, 300_000)) + " |")
        singles = [a for a, b in choice if a.startswith("ko-") and a != "ko-all" and b == 100_000]
        cells = [fmt(stat(sum(values(j, "sf19-emp1", b) - values(j, a, b) for a in singles))) for b in (100_000, 300_000)]
        print(f"| sum of the {len(singles)} single effects, for comparison with the first line | " + " | ".join(cells) + " |")
        print()


def factor(b, u, ys, boot):
    """f such that the second arm at b * f reaches the first arm's mean e; clamped to the measured range of the second arm."""
    pick = (lambda v: np.nanmean(v)) if boot is None else (lambda v: np.nanmean(v[boot]))
    x = np.log([z for z, _ in ys])
    y = np.maximum.accumulate([pick(v) for _, v in ys])
    t = pick(u)
    if t >= y[-1]:
        return ys[-1][0] / b
    if t <= y[0]:
        return ys[0][0] / b
    k = int(np.searchsorted(y, t, side="right"))
    return float(np.exp(x[k - 1] + (t - y[k - 1]) / (y[k] - y[k - 1]) * (x[k] - x[k - 1])) / b)


if __name__ == "__main__":
    main()
