"""Paired comparison of the population games: the same start positions, one configuration against 'old'.

    paired.py FILE.jsonl ...

plies: length of the game. waste: plies used beyond the exact distance at the start, over games both sides won.
"""
import collections
import json
import random
import sys

rows = collections.defaultdict(dict)
for path in sys.argv[1:]:
    for r in map(json.loads, open(path, encoding="ascii")):
        rows[r["set"], r["net"], r["nodes"]].setdefault(r["jar"] + ("-" + r["off"] if r["off"] else ""), {})[r["fen"]] = r


def sign_flip(d, rounds=20000):
    """Two-sided permutation test of a mean paired difference."""
    rng, seen = random.Random(1), abs(sum(d))
    return (1 + sum(abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= seen for _ in range(rounds))) / (rounds + 1)


for key, configs in rows.items():
    base = configs["old"]
    print(*key)
    for name, games in configs.items():
        won = [f for f in games if games[f]["result"] == "completed win"]
        both = [f for f in won if f in base and base[f]["result"] == "completed win"]
        d = [games[f]["plies"] - base[f]["plies"] for f in both]
        same = sum(games[f]["moves"] == base[f]["moves"] for f in games if f in base)
        print(f"  {name:32s} n {len(games):3d} won {len(won):3d} | mean plies {sum(games[f]['plies'] for f in both) / max(1, len(both)):5.1f}"
              f" longest {max((games[f]['plies'] for f in won), default=0):3d}"
              f" | against old {sum(d) / max(1, len(d)):+5.1f} plies, longer {sum(x > 0 for x in d)} shorter {sum(x < 0 for x in d)}"
              f" p {sign_flip(d) if any(d) else 1:.4f} | same game {same}"
              f" | depth {sum(sum(filter(None, g['depths'])) for g in games.values()) / sum(len(g['depths']) for g in games.values()):.1f}")
