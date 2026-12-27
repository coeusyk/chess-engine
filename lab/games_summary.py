"""How often the promotion rule acts in the searches of the games. Intervals are bootstraps over games.
   python3 games_summary.py classical|nnue"""
import glob
import json
import random
import sys

ev = sys.argv[1]
rows = [json.loads(line) for name in sorted(glob.glob(f"lab-out/games-{ev}-*.jsonl")) for line in open(name)]
games = {}
for r in rows:
    games.setdefault(r["g"], []).append(r)


def report(label, sel):
    if not sel:
        return
    t = [sum(r["c"][j] for r in sel) for j in range(10)]
    e = t[0] + t[1]
    print(ev, label, "searches", len(sel), "entries", e,
          "promo/entries %.6f" % (t[3] / e), "changed/entries %.6f" % (t[5] / e),
          "promo/ordered %.6f" % (t[3] / t[2]),
          "searches with any %.4f" % (sum(r["c"][3] > 0 for r in sel) / len(sel)),
          "with 0.1 percent %.4f" % (sum(r["c"][3] >= 0.001 * (r["c"][0] + r["c"][1]) for r in sel) / len(sel)),
          "with 1 percent %.4f" % (sum(r["c"][3] >= 0.01 * (r["c"][0] + r["c"][1]) for r in sel) / len(sel)))


report("all", rows)
t = [sum(r["c"][j] for r in rows) for j in range(10)]
print(ev, "counts", dict(zip("ab q ordered promo tt changed tried cut losing losingcut".split(), t)))
for lo, hi in ((0, 40), (40, 80), (80, 120), (120, 180), (180, 1000)):
    report(f"ply {lo} to {hi - 1}", [r for r in rows if lo <= r["ply"] < hi])
for lo, hi in ((25, 33), (17, 25), (11, 17), (7, 11), (2, 7)):
    report(f"men {lo} to {hi - 1}", [r for r in rows if lo <= r["men"] < hi])
per_game = [[sum(r["c"][j] for r in g) for j in range(10)] for g in games.values()]
rng = random.Random(1)
for label, j in (("promo/entries", 3), ("changed/entries", 5)):
    boot = []
    for _ in range(10000):
        s = rng.choices(per_game, k=len(per_game))
        boot.append(sum(x[j] for x in s) / sum(x[0] + x[1] for x in s))
    boot.sort()
    print(ev, label, "95 percent over games %.6f to %.6f" % (boot[250], boot[9749]))
n = len(per_game)
print(ev, "games", n, "with any promo node", sum(x[3] > 0 for x in per_game),
      "with any order change", sum(x[5] > 0 for x in per_game),
      "with promo nodes at 0.1 percent of the game's entries", sum(x[3] >= 0.001 * (x[0] + x[1]) for x in per_game))
