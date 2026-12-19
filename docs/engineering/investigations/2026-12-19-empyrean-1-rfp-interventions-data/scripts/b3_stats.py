"""Slice B3 analysis: false-cut rates per evaluator, by depth, by static evaluation, by clearance and by material, and the
preregistered test (see B3-PREREGISTRATION.md).

Usage: python b3_stats.py VERIFY_CLASSICAL.tsv VERIFY_NETWORK.tsv
Each input line: evaluator, set, index, fen, depth, alpha, beta, static evaluation, margin, cut number, then the
verification result: score, depth reached, nodes, complete, reverse futility cuts made (must be 0).
A cut is false when its verification search is complete and scores below the cut's beta. Incomplete verifications are
counted and left out of the rates.
"""
import math
import sys
from collections import defaultdict


NODE_LIMIT = 5_000_000


def load(path):
    rows = []
    for line in open(path):
        f = line.rstrip("\n").split("\t")
        r = dict(ev=f[0], set=f[1], idx=int(f[2]), fen=f[3], depth=int(f[4]), alpha=int(f[5]), beta=int(f[6]),
                 se=int(f[7]), margin=int(f[8]), n=int(f[9]), score=int(f[10]), reached=int(f[11]), nodes=int(f[12]),
                 flag=f[13] == "1", cuts=int(f[14]))
        # The preregistration counts a verification as incomplete only when it exhausts the node limit. The flag written by
        # B3Verify (depth reached) is also 0 when the search stops early on a proven mate, which is a finished search, so the
        # analysis uses the node count instead. Every flag-0 line of this data is such a positive mate score.
        r["complete"] = r["nodes"] < NODE_LIMIT
        r["false"] = r["complete"] and r["score"] < r["beta"]
        r["clear"] = r["se"] - r["margin"] - r["beta"]
        rows.append(r)
    return rows


def material(fen):
    board = fen.split()[0]
    w = {c: board.count(c) for c in "NBRQ"}
    b = {c: board.count(c.lower()) for c in "NBRQ"}
    if not any(w.values()) and not any(b.values()):
        return "pawn ending"
    if not (w["R"] or w["Q"] or b["R"] or b["Q"]) and w["N"] + w["B"] <= 1 and b["N"] + b["B"] <= 1:
        return "at most one minor piece per side"
    return "other"


def se_bin(se):
    a = abs(se)
    for lo, hi in ((0, 200), (200, 500), (500, 1000), (1000, 2000)):
        if lo <= a < hi:
            return f"{lo}-{hi}"
    return "2000+"


def clear_bin(c):
    for lo, hi in ((0, 100), (100, 300), (300, 1000)):
        if lo <= c < hi:
            return f"{lo}-{hi}"
    return "1000+"


def fisher(a, n1, c, n2):
    """Fisher's exact test for false counts a of n1 (network) and c of n2 (Classical). Returns one-sided
    (network rate greater) and two-sided p."""
    k, n = a + c, n1 + n2
    lo, hi = max(0, k - n2), min(k, n1)
    den = math.comb(n, n1)
    probs = {x: math.comb(k, x) * math.comb(n - k, n1 - x) / den for x in range(lo, hi + 1)}
    one = sum(p for x, p in probs.items() if x >= a)
    two = sum(p for p in probs.values() if p <= probs[a] * (1 + 1e-12))
    return min(1.0, one), min(1.0, two)


def wilson(x, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = x / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return centre - half, centre + half


def tally(rows, key):
    t = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["complete"]:
            k = key(r)
            t[k][1] += 1
            t[k][0] += r["false"]
    return t


def table(title, cn, cc, keys):
    print(f"\n{title}")
    print("group\tClassical false/n\tClassical rate\tnetwork false/n\tnetwork rate\trate ratio\tFisher one-sided p\tFisher two-sided p")
    for k in keys:
        c, n = cc.get(k, [0, 0]), cn.get(k, [0, 0])
        rc = c[0] / c[1] if c[1] else float("nan")
        rn = n[0] / n[1] if n[1] else float("nan")
        ratio = rn / rc if rc else (float("inf") if rn > 0 else float("nan"))
        p1, p2 = fisher(n[0], n[1], c[0], c[1]) if c[1] and n[1] else (float("nan"), float("nan"))
        print(f"{k}\t{c[0]}/{c[1]}\t{rc:.4f}\t{n[0]}/{n[1]}\t{rn:.4f}\t{ratio:.2f}\t{p1:.4f}\t{p2:.4f}")


def main():
    cl, nw = load(sys.argv[1]), load(sys.argv[2])
    for name, rows in (("Classical", cl), ("network", nw)):
        bad = sum(r["cuts"] != 0 for r in rows)
        inc = sum(not r["complete"] for r in rows)
        pos = len({(r["set"], r["idx"]) for r in rows})
        print(f"{name}: {len(rows)} sampled cuts from {pos} distinct positions, {inc} verifications incomplete, "
              f"{bad} verification searches that still made a reverse futility cut (must be 0)")
    tc, tn = tally(cl, lambda r: "overall"), tally(nw, lambda r: "overall")
    for name, t in (("Classical", tc), ("network", tn)):
        x, n = t["overall"]
        lo, hi = wilson(x, n)
        print(f"{name} overall false-cut rate {x}/{n} = {x / n:.4f} (95% Wilson {lo:.4f} to {hi:.4f})")
    table("Overall (the preregistered test)", tn, tc, ["overall"])
    xn, nn = tn["overall"]
    xc, nc = tc["overall"]
    # The preregistration does not say how a zero denominator is read. A ratio x/0 with x > 0 is taken as unbounded, so it
    # is at least 1.5; the continuity-corrected ratio (0.5 added to each count and 1 to each total) is printed beside it.
    ratio = (xn / nn) / (xc / nc) if xc else (float("inf") if xn else float("nan"))
    corrected = ((xn + 0.5) / (nn + 1)) / ((xc + 0.5) / (nc + 1))
    p1, p2 = fisher(xn, nn, xc, nc)
    print(f"H-margin: rate ratio {ratio:.2f} (continuity-corrected {corrected:.1f}), one-sided p {p1:.4f}, two-sided p "
          f"{p2:.4f}; supported = {p1 < 0.05 and ratio >= 1.5}")
    # Sensitivity to the verifications that did not finish inside the node limit.
    ic, inn = sum(not r["complete"] for r in cl), sum(not r["complete"] for r in nw)
    p_bad = fisher(xn, nn + inn, xc + ic, nc + ic)[0]
    p_good = fisher(xn + inn, nn + inn, xc, nc + ic)[0]
    print(f"Sensitivity: counting the {ic} incomplete Classical verifications as false and the {inn} incomplete network ones "
          f"as not false gives one-sided p {p_bad:.4f}; counting the network ones as false and Classical's as not false gives "
          f"{p_good:.4f}")
    table("By remaining depth of the cut", tally(nw, lambda r: r["depth"]), tally(cl, lambda r: r["depth"]),
          sorted({r["depth"] for r in cl + nw}))
    bins = ["0-200", "200-500", "500-1000", "1000-2000", "2000+"]
    table("By |static evaluation| at the cut", tally(nw, lambda r: se_bin(r["se"])), tally(cl, lambda r: se_bin(r["se"])), bins)
    cb = ["0-100", "100-300", "300-1000", "1000+"]
    table("By clearance (static evaluation minus margin minus beta)", tally(nw, lambda r: clear_bin(r["clear"])),
          tally(cl, lambda r: clear_bin(r["clear"])), cb)
    mats = ["pawn ending", "at most one minor piece per side", "other"]
    table("By material", tally(nw, lambda r: material(r["fen"])), tally(cl, lambda r: material(r["fen"])), mats)
    table("By side to move", tally(nw, lambda r: r["fen"].split()[1]), tally(cl, lambda r: r["fen"].split()[1]), ["w", "b"])
    table("By source set", tally(nw, lambda r: r["set"]), tally(cl, lambda r: r["set"]), ["mates", "par"])
    # the false cuts' size: how far below beta the verification scored
    for name, rows in (("Classical", cl), ("network", nw)):
        gaps = sorted(r["beta"] - r["score"] for r in rows if r["false"])
        if gaps:
            print(f"{name} false cuts: beta minus verified score, median {gaps[len(gaps) // 2]}, "
                  f"90th percentile {gaps[int(0.9 * (len(gaps) - 1))]}, maximum {gaps[-1]}")
        mate = sum(1 for r in rows if r["false"] and abs(r["score"]) >= 90000)
        print(f"{name} false cuts whose verified score is a mate score: {mate}")


if __name__ == "__main__":
    main()
