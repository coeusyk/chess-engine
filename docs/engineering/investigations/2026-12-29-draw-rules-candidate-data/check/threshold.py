"""Positions with a short forced mate, replayed at every halfmove clock from 92 to 99.

For each clock the reference says whether a mate within 3 moves still exists under the fifty-move rule. The engines
are searched to depth 8. A mate score without such a mate is false. No mate score where one exists is a miss.
Arguments: scratch folder, develop jar, candidate jar, positions wanted, seed.
"""
import collections
import random
import sys

import chess

from fmr_fuzz import loses, memo, position, wins
from uci import Engine

out, dev, cand, wanted, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
rng = random.Random(seed)
engines = {(b, e): Engine(j, e) for b, j in (("dev", dev), ("cand", cand)) for e in ("classical", "nnue")}


def with_clock(fen, clock):
    parts = fen.split()
    parts[4] = str(clock)
    return " ".join(parts)


def mate_distance(fen):
    """Shortest forced mate of the side to move in moves, 1 to 3, or None."""
    b = chess.Board(fen)
    for k in (1, 2, 3):
        if wins(b, 2 * k - 1):
            return k
    return None


found = []
tries = 0
while len(found) < wanted:
    tries += 1
    fen = with_clock(position(rng), 0)
    memo.clear()
    # the reference is slow without the clock to cut its lines, so an engine proposes and the reference confirms
    score = engines[("dev", "classical")].search("position fen " + fen, "go depth 8")[1]
    if not score or score[0] != "mate" or not 1 <= score[1] <= 3 or (score[1] == 1 and rng.random() > 0.1):
        continue
    if wins(chess.Board(fen), 2 * score[1] - 1):
        found.append((fen, score[1]))

stats = collections.Counter()
examples = collections.defaultdict(list)
for fen, k0 in found:
    for clock in range(92, 100):
        f = with_clock(fen, clock)
        memo.clear()
        truth = mate_distance(f)
        stats["cases"] += 1
        if truth:
            stats["cases with a mate under the rule"] += 1
            if 100 - clock == 2 * truth - 1:
                stats["cases where the mate lands on the hundredth half move"] += 1
        else:
            stats["cases where the rule forbids the mate"] += 1
        for key, engine in engines.items():
            best, score, _, _ = engine.search("position fen " + f, "go depth 8")
            claimed = score[1] if score and score[0] == "mate" and not score[2] else None
            if claimed is not None and claimed > 0:
                if claimed > 3:
                    real = True if wins(chess.Board(f), 2 * claimed - 1) else False
                else:
                    real = truth is not None and truth <= claimed
                if not real:
                    stats[key + ("false",)] += 1
                    examples[key + ("false",)].append((f, claimed, best))
            elif claimed is not None and claimed < 0:
                if not loses(chess.Board(f), -2 * claimed):
                    stats[key + ("false",)] += 1
                    examples[key + ("false",)].append((f, claimed, best))
            if truth:
                if claimed is None or claimed <= 0:
                    stats[key + ("miss",)] += 1
                    examples[key + ("miss",)].append((f, truth, best, score))

for engine in engines.values():
    engine.close()
print("base positions", len(found), "tries", tries)
for k, v in sorted(stats.items(), key=str):
    print(k, v)
for k, v in sorted(examples.items()):
    for e in v[:4]:
        print(k, e)
