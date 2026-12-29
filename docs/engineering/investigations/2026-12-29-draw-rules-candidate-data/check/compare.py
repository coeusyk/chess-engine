"""Fixed-node searches of the sampled game positions with the develop jar and the candidate jar, both evaluators.

Arguments: scratch folder, develop jar, candidate jar, node limit.
"""
import collections
import json
import sys

from uci import Engine

out, dev, cand, nodes = sys.argv[1:5]
sample = [json.loads(line) for line in open(out + "/sample.jsonl")]
strata = json.load(open(out + "/strata.json"))
engines = {(b, e): Engine(j, e) for b, j in (("dev", dev), ("cand", cand)) for e in ("classical", "nnue")}

rows = []
for i, s in enumerate(sample):
    position = "position fen " + s["fen"] + (" moves " + " ".join(s["moves"]) if s["moves"] else "")
    row = {"stratum": s["stratum"], "set": s["set"], "game": s["game"], "ply": s["ply"]}
    for (b, e), engine in engines.items():
        best, score, searched, _ = engine.search(position, "go nodes " + nodes)
        row[b + "." + e] = [best, score]
    rows.append(row)
    if (i + 1) % 250 == 0:
        print("done", i + 1, flush=True)

# control: the develop jar against itself on every 10th position, so a difference is not mere noise
control = 0
control_diff = 0
for s in sample[::10]:
    position = "position fen " + s["fen"] + (" moves " + " ".join(s["moves"]) if s["moves"] else "")
    for e in ("classical", "nnue"):
        a = engines[("dev", e)].search(position, "go nodes " + nodes)[:2]
        b = engines[("dev", e)].search(position, "go nodes " + nodes)[:2]
        control += 1
        control_diff += a != b
print("control: develop against itself", control, "pairs,", control_diff, "differ")
for engine in engines.values():
    engine.close()

with open(out + "/compare.jsonl", "w") as f:
    for row in rows:
        f.write(json.dumps(row) + "\n")

total_population = sum(v["population"] for v in strata.values())
for e in ("classical", "nnue"):
    n = collections.Counter()
    move = collections.Counter()
    score = collections.Counter()
    either = collections.Counter()
    for row in rows:
        s = row["stratum"]
        a, b = row["dev." + e], row["cand." + e]
        n[s] += 1
        move[s] += a[0] != b[0]
        score[s] += a[1] != b[1]
        either[s] += a != b
    print("== " + e)
    print("%-28s %10s %6s %8s %8s %8s" % ("stratum", "population", "sample", "move", "score", "either"))
    weighted = [0.0, 0.0, 0.0]
    for s in sorted(strata):
        pop = strata[s]["population"]
        print("%-28s %10d %6d %8d %8d %8d" % (s, pop, n[s], move[s], score[s], either[s]))
        for k, c in enumerate((move, score, either)):
            weighted[k] += c[s] / n[s] * pop / total_population
    print("raw: move %d score %d either %d of %d" % (sum(move.values()), sum(score.values()), sum(either.values()),
                                                      len(rows)))
    print("weighted to the games: move %.4f%% score %.4f%% either %.4f%%" % tuple(100 * w for w in weighted))
