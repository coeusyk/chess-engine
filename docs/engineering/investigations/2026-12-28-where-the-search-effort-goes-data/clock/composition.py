"""Game lengths behind the clock study's sample, against all games with a position in the same stratum.

python3 composition.py DIR, where DIR holds match.pgn and results/probe-m*.jsonl (lab/g1 on branch lab/g1-clock).
The sample is rebuilt with probe.sample itself and checked against the probe rows."""
import glob
import json
import statistics
import sys
import types

sys.modules["chess"] = types.ModuleType("chess")  # probe.py imports it, probe.sample does not use it
import games as G
import probe


def last(game):
    return max(m["k"] for m in game["moves"])


def share(lengths, k):
    return f"{100 * sum(x >= k for x in lengths) / len(lengths):.0f}"


games = G.load(sys.argv[1] + "/match.pgn")
sample = probe.sample(games)
rows = {(r["game"], r["s"], r["half"]) for f in glob.glob(sys.argv[1] + "/results/probe-m*.jsonl")
        for r in map(json.loads, open(f, encoding="utf-8"))}
keys = {(p["game"]["index"], p["s"], p["half"]) for p in sample}
print(f"sampled positions {len(sample)}, probe rows {len(rows)}, in both {len(keys & rows)}")
print("sampled games / all games with a position in the stratum")
for s, (lo, _) in enumerate(G.STRATA):
    every = [last(g) for g in games if any(G.stratum(m["k"]) == s for m in g["moves"])]
    taken = [last(p["game"]) for p in sample if p["s"] == s]
    print(f"stratum from move {lo}: reach move 40 {share(taken, 40)} / {share(every, 40)} percent, "
          f"reach move 60 {share(taken, 60)} / {share(every, 60)} percent, "
          f"median last move {statistics.median(taken):g} / {statistics.median(every):g}")
