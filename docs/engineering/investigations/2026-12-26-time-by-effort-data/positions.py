"""Clock use in the saved matches (question 1) and one sampled position per game.

Usage: python3 -I positions.py <data dir> <evaluator> [...]
Reads <data dir>/<evaluator>.ply.tsv (PgnReplayer output), writes <evaluator>.pos.tsv and <evaluator>.meta.tsv.
"""
import random
import sys

BASE_MS, INC_MS, OVERHEAD_MS = 5000, 50, 30


def limits(remaining, inc, move_number, overhead=OVERHEAD_MS):
    """TimeManager.configureClock, integer arithmetic."""
    divisor = max(15, min(40, 50 - max(0, move_number)))
    soft = remaining // divisor + inc * 3 // 4 - overhead
    third = remaining // 3 if remaining >= 0 else -((-remaining) // 3)
    hard = min(third, soft * 2) - overhead
    soft_limit = max(soft, 50)
    hard_limit = max(hard, soft_limit + 50)
    safety = max(1, (remaining - overhead) // 2)
    return min(soft_limit, safety), min(hard_limit, safety)


def games(path):
    plies = []
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if f[0] == "GAME":
            if plies:
                yield plies
            plies = []
        elif f[0] == "PLY":
            plies.append(f)
    if plies:
        yield plies


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def main(data, evaluator):
    rng = random.Random(20261226)
    moves, picks, min_clock = [], [], []
    for plies in games(f"{data}/{evaluator}.ply.tsv"):
        remaining = {"w": BASE_MS, "b": BASE_MS}
        low = BASE_MS
        candidates = []
        for p in plies:
            gid, ply, fen, kind, depth, time_s = p[1], p[2], p[5], p[13], p[15], p[16]
            fields = fen.split()
            side, move_number = fields[1], max(1, int(fields[5])) - 1
            if not time_s:
                continue
            spent = round(float(time_s) * 1000)
            rem = remaining[side]
            soft, hard = limits(rem, INC_MS, move_number)
            # depth 64 and 0 s rows are draw or mate annotations, not searches
            if depth and int(depth) < 40 and spent > 0:
                row = (gid, ply, fen, move_number, rem, spent, int(depth), soft, hard)
                moves.append(row)
                if kind == "cp":
                    candidates.append(row)
            remaining[side] = rem - spent + INC_MS
            low = min(low, remaining[side])
        min_clock.append(low)
        if candidates:
            picks.append(rng.choice(candidates))
    rng.shuffle(picks)

    ratio = [m[5] / m[7] for m in moves]
    n = len(moves)
    print(f"== {evaluator}: {len(min_clock)} games, {n} searched moves, {len(picks)} sampled positions")
    print(f"time/soft: mean {sum(ratio) / n:.3f}, p10 {pct(ratio, .1):.2f}, median {pct(ratio, .5):.2f}, "
          f"p90 {pct(ratio, .9):.2f}; total time / total soft {sum(m[5] for m in moves) / sum(m[7] for m in moves):.3f}")
    print(f"moves past soft {sum(r > 1 for r in ratio) / n:.1%}; at or past hard (within 5 ms) "
          f"{sum(m[5] >= m[8] - 5 for m in moves) / n:.2%}")
    print(f"mean ms: spent {sum(m[5] for m in moves) / n:.1f}, soft {sum(m[7] for m in moves) / n:.1f}, "
          f"hard {sum(m[8] for m in moves) / n:.1f}, remaining {sum(m[4] for m in moves) / n:.0f}")
    for lo, hi in ((0, 10), (10, 20), (20, 35), (35, 60), (60, 1000)):
        band = [m for m in moves if lo <= m[3] < hi]
        if band:
            print(f"  move {lo}-{hi}: n={len(band)} time/soft {sum(m[5] for m in band) / sum(m[7] for m in band):.3f} "
                  f"spent {sum(m[5] for m in band) / len(band):.0f} ms remaining {sum(m[4] for m in band) / len(band):.0f} ms "
                  f"depth {sum(m[6] for m in band) / len(band):.1f}")
    print(f"lowest clock of a game: p1 {pct(min_clock, .01)} ms, median {pct(min_clock, .5)} ms")

    with open(f"{data}/{evaluator}.pos.tsv", "w") as pos, open(f"{data}/{evaluator}.meta.tsv", "w") as meta:
        for i, m in enumerate(picks):
            pid = f"{evaluator}-{i}"
            pos.write(f"{pid}\t{m[2]}\n")
            meta.write("\t".join(map(str, (pid, m[0], m[1], m[3], m[4], m[5], m[6]))) + "\n")


if __name__ == "__main__":
    assert limits(5000, 50, 0) == (132, 234), limits(5000, 50, 0)
    for name in sys.argv[2:]:
        main(sys.argv[1], name)
