"""Slice B2: the network's static evaluation against Classical's, in bins of Classical's absolute evaluation.

Usage: python b2_stats.py static-scale-b2.tsv      (set, index, pieces, classical, network; StaticScale.java output)
Per set (mates = rows 1,001 to 1,500 of mates.tsv, par = the 2,000 parity positions) and for both together, per bin
of |Classical| (0-200, 200-500, 500-1000, 1000-2000, 2000 and above): n, the medians of |Classical| and |network|, the
median ratio |network|/|Classical| with its quartiles and 10th/90th percentiles (positions with Classical = 0 are left
out of the ratio), the median signed ratio network/Classical with quartiles over the positions whose scores have the
same sign, and the number of positions where the signs differ. Positions in check were left out by StaticScale.
"""
import statistics as st
import sys

BINS = [(0, 200), (200, 500), (500, 1000), (1000, 2000), (2000, 10**9)]


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))]


def label(lo, hi):
    return f"{lo}-{hi}" if hi < 10**9 else f"{lo}+"


def main():
    rows = [line.rstrip("\n").split("\t") for line in open(sys.argv[1])]
    data = {"mates": [], "par": [], "both": []}
    for s, _, _, c, n in rows:
        data[s].append((int(c), int(n)))
        data["both"].append((int(c), int(n)))
    print("set\tbin_abs_classical\tn\tmedian_abs_classical\tmedian_abs_network\tmedian_ratio_abs\tq25\tq75\tq10\tq90"
          "\tmedian_signed_ratio\tsq25\tsq75\tn_same_sign\tn_opposite_sign")
    for name in ("mates", "par", "both"):
        for lo, hi in BINS:
            sel = [(c, n) for c, n in data[name] if lo <= abs(c) < hi]
            if not sel:
                print(f"{name}\t{label(lo, hi)}\t0")
                continue
            ratios = [abs(n) / abs(c) for c, n in sel if c != 0]
            same = [n / c for c, n in sel if c != 0 and c * n > 0]
            opp = sum(1 for c, n in sel if c * n < 0)
            print("\t".join(str(x) for x in (
                name, label(lo, hi), len(sel), st.median(abs(c) for c, _ in sel), st.median(abs(n) for _, n in sel),
                f"{st.median(ratios):.2f}" if ratios else "-", f"{q(ratios, .25):.2f}" if ratios else "-",
                f"{q(ratios, .75):.2f}" if ratios else "-", f"{q(ratios, .10):.2f}" if ratios else "-",
                f"{q(ratios, .90):.2f}" if ratios else "-",
                f"{st.median(same):.2f}" if same else "-", f"{q(same, .25):.2f}" if same else "-",
                f"{q(same, .75):.2f}" if same else "-", len(same), opp)))


if __name__ == "__main__":
    main()
