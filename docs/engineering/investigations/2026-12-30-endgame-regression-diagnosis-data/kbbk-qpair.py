"""Paired single move quality: the same positions, each file against the first one. lost: plies further from mate than the best move.

    qpair.py BASE.jsonl OTHER.jsonl ...
"""
import json
import random
import sys


def load(path):
    return {r["fen"]: r for r in map(json.loads, open(path, encoding="ascii")) if r["set"] == "kbbk"}


def sign_flip(d, rounds=20000):
    rng, seen = random.Random(1), abs(sum(d))
    return (1 + sum(abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= seen for _ in range(rounds))) / (rounds + 1)


base = load(sys.argv[1])
for path in sys.argv[1:]:
    rows = load(path)
    keys = [f for f in rows if f in base and rows[f]["lost"] is not None and base[f]["lost"] is not None]
    d = [rows[f]["lost"] - base[f]["lost"] for f in keys]
    n = len(keys)
    print(f"{path:24s} n {n:4d} lost {sum(rows[f]['lost'] for f in keys) / n:5.3f} best {100 * sum(rows[f]['lost'] == 0 for f in keys) / n:4.1f}%"
          f" depth {sum(rows[f]['depth'] for f in keys) / n:4.1f} | against first {sum(d) / n:+.3f} worse {sum(x > 0 for x in d)} better {sum(x < 0 for x in d)}"
          f" p {sign_flip(d) if any(d) else 1:.4f}")
