"""Part B of plan.md. python3 -I analyze.py POSITIONS_FOLDER   reads features.tsv, sf.tsv and, when there, vex.tsv."""
import csv
import math
import os
import random
import statistics
import sys

SEED, RESAMPLES = 20261226, 10_000


def table(name):
    return list(csv.DictReader(open(name), delimiter="\t"))


def per_position(rows, value):
    """id -> mean over the position's cuts of value(m) - value(today)."""
    out = {}
    for r in rows:
        out.setdefault(r["id"], []).append(value[r["id"], r["m"]] - value[r["id"], r["today"]])
    return {k: statistics.fmean(v) for k, v in out.items()}


def interval(values, level=0.95):
    rng = random.Random(SEED)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(RESAMPLES))
    tail = (1 - level) / 2
    return means[int(tail * RESAMPLES)], means[int((1 - tail) * RESAMPLES) - 1]


def sign_p(wins, losses):
    n = wins + losses
    return sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n if n else 1.0


def difference_interval(a, b, level):
    """Bootstrap over positions of mean(a) - mean(b); a position may be in both."""
    rng = random.Random(SEED)
    ids = sorted(set(a) | set(b))
    out = []
    for _ in range(RESAMPLES):
        pick = rng.choices(ids, k=len(ids))
        x, y = [a[i] for i in pick if i in a], [b[i] for i in pick if i in b]
        if x and y:
            out.append(statistics.fmean(x) - statistics.fmean(y))
    out.sort()
    tail = (1 - level) / 2
    return out[int(tail * len(out))], out[int((1 - tail) * len(out)) - 1]


def is_capture_or_promotion(fen, move):
    ranks = fen.split()[0].split("/")
    board = {}
    for i, rank in enumerate(ranks):
        f = 0
        for c in rank:
            if c.isdigit():
                f += int(c)
            else:
                board["abcdefgh"[f] + str(8 - i)] = c
                f += 1
    start, end = move[:2], move[2:4]
    return len(move) == 5 or end in board or (board[start] in "Pp" and start[0] != end[0])


def show(label, rows, value, threshold):
    d = per_position(rows, value)
    values = list(d.values())
    lo, hi = interval(values)
    better = sum(v > threshold for v in values)
    worse = sum(v < -threshold for v in values)
    print(f"  {label}: {len(values)} positions, mean {statistics.fmean(values):+.4f} (95% {lo:+.4f} to {hi:+.4f}), "
          f"median {statistics.median(values):+.4f}, m better {better}, today better {worse}, p {sign_p(better, worse):.2g}")


def main():
    folder = sys.argv[1]
    fens = {}
    for ev in ("classical", "nnue"):
        fens.update(line.rstrip("\n").split("\t") for line in open(f"{folder}/{ev}.pos.tsv"))
    rows = table("features.tsv")
    for r in rows:
        r["capture"] = is_capture_or_promotion(fens[r["id"]], r["m"])
    sf = {}
    for line in open("sf.tsv"):
        pid, move, _, _, w, d, _, _ = line.rstrip("\n").split("\t")
        sf[pid, move] = (int(w) + int(d) / 2) / 1000
    graders = [("G1 Stockfish 18 expected score", sf, 0.02)]
    if os.path.exists("vex.tsv"):
        vex = {}
        for line in open("vex.tsv"):
            pid, move, score = line.split("\t")[:3]
            vex[pid, move] = max(-1000, min(1000, int(score)))
        graders.append(("G2 Vex searchmoves 3,000,000 calls, cp", vex, 20))
    for name, value, threshold in graders:
        print(f"{name} (m minus today; better means more than {threshold})")
        show("pooled", rows, value, threshold)
        for ev in ("classical", "nnue"):
            show(ev, [r for r in rows if r["evaluator"] == ev], value, threshold)

    conditions = {
        "C1 an exact score at least s_m": lambda r: r["hole"] == "1",
        "C2 P failed low in the failed pass": lambda r: r["p_state"] == "failed low",
        "C3 margin over beta1 at least 25": lambda r: int(r["margin"]) >= 25,
        "C4 cut iteration depth at least 8": lambda r: int(r["depth"]) >= 8,
        "C5 more than one fail high": lambda r: int(r["fail_highs"]) > 1,
        "C6 m a capture or promotion": lambda r: r["capture"],
    }
    print("Conditions on G1 (difference interval at 1 - 0.05/6)")
    for name, test in conditions.items():
        yes, no = [r for r in rows if test(r)], [r for r in rows if not test(r)]
        show(f"{name}: yes ({len(yes)} cuts)", yes, sf, 0.02)
        show(f"{name}: no  ({len(no)} cuts)", no, sf, 0.02)
        if yes and no:
            lo, hi = difference_interval(per_position(yes, sf), per_position(no, sf), 1 - 0.05 / 6)
            print(f"    yes minus no: {lo:+.4f} to {hi:+.4f}")

    d = per_position(rows, sf)
    print("Worst positions on G1")
    for pid in sorted(d, key=d.get)[:10]:
        r = min((r for r in rows if r["id"] == pid), key=lambda r: sf[pid, r["m"]] - sf[pid, r["today"]])
        print(f"  {pid} d={r['depth']} m={r['m']} ({sf[pid, r['m']]:.3f}) today={r['today']} ({sf[pid, r['today']]:.3f})"
              f" P={r['P']} s_m={r['s_m']} beta1={r['beta1']} prev={r['prev_score']} P-state={r['p_state']}"
              f" fail_highs={r['fail_highs']} again={r['again']} depth_final={r['depth_final']} {fens[pid]}")


if __name__ == "__main__":
    main()
