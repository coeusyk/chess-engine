"""Length bias of discarding and replaying an interrupted SPRT segment. Offline, plays nothing.

    python3 length_bias.py MATCH.pgn.gz

Part 1 is a toy with a strong correlation between a segment's score and its duration. It checks the prediction that one
interruption at a time independent of the results shifts the expected committed total by -Cov(score, duration) / E[duration]
when the segment in flight is discarded and replayed, and by 0 when that segment is finished first.
Part 2 puts the real size on that formula: it resamples the opening pairs of an archived SPRT, plays 64-game segments on
6 slots with the recorded game durations, and converts the shift to the Cute Chess LLR at the counts of the archive.
"""
import gzip
import importlib.util
import random
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[4] / "tools"
spec = importlib.util.spec_from_file_location("analyze", TOOLS / "release-sprt-analyze.py")
analyze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyze)
VALUE = {"W": 1.0, "D": 0.5, "L": 0.0}


def toy(trials=400000):
    rng = random.Random(7)

    def segment():
        z = rng.gauss(0, 1)
        return z, 10 + 3 * (0.8 * z + 0.6 * rng.gauss(0, 1))
    replayed, finished = [], []
    for _ in range(trials):
        stop, clock, total = rng.uniform(200, 300), 0.0, 0.0
        while True:
            score, duration = segment()
            if clock + duration > stop:
                break
            clock, total = clock + duration, total + score
        replayed.append(total + segment()[0])
        finished.append(total + score)
    for name, values in (("discard and replay", replayed), ("finish the segment, then pause", finished)):
        print(f"toy, {name}: shift {st.mean(values):+.3f}, se {st.stdev(values) / trials ** 0.5:.3f}")
    print(f"toy, predicted shift of discard and replay: {-0.8 * 3 / 10:+.3f}")


def archive(path, segments=60000):
    by_opening, counts = defaultdict(list), Counter()
    for block in re.split(r"(?m)^(?=\[Event\s)", gzip.open(path, "rt").read()):
        tags = dict(re.findall(r'(?m)^\[(\w+) "(.*)"\]', block))
        if tags.get("Result") in ("1-0", "0-1", "1/2-1/2"):
            h, m, s = map(float, tags["GameDuration"].split(":"))
            side = "D" if tags["Result"] == "1/2-1/2" else "W" if (tags["Result"] == "1-0") == (tags["White"] == "NEW") else "L"
            counts[side] += 1
            by_opening[analyze.position_key(tags["FEN"])].append((side, 3600 * h + 60 * m + s))
    pairs = [games for games in by_opening.values() if len(games) == 2]
    rng = random.Random(1)
    scores, draws, durations = [], [], []
    for _ in range(segments):
        slots, seen = [0.0] * 6, Counter()
        for pair in rng.choices(pairs, k=32):
            for side, seconds in pair:
                slots[slots.index(min(slots))] += seconds
                seen[side] += 1
        scores.append(sum(VALUE[k] * n for k, n in seen.items()))
        draws.append(seen["D"])
        durations.append(max(slots))
    mean = st.mean(durations)
    d_score, d_draws = -st.covariance(scores, durations) / mean, -st.covariance(draws, durations) / mean
    w, l, d = counts["W"], counts["L"], counts["D"]
    shifted = analyze.cutechess_llr(w + d_score - d_draws / 2, l - d_score - d_draws / 2, d + d_draws, 0, 5)
    print(f"archive: {w + l + d} games, {len(pairs)} complete pairs, segment {mean:.1f} s, "
          f"cv {st.stdev(durations) / mean:.3f}, corr(score, duration) {st.correlation(scores, durations):.3f}, "
          f"corr(draws, duration) {st.correlation(draws, durations):.3f}")
    print(f"archive, shift per interruption: {d_score:+.4f} score points, {d_draws:+.4f} draws, "
          f"{shifted - analyze.cutechess_llr(w, l, d, 0, 5):+.5f} LLR")


if __name__ == "__main__":
    toy()
    archive(sys.argv[1])
