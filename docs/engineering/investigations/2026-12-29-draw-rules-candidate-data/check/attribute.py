"""Which correction moves each differing position: the candidate without one correction is searched as well.

Arguments: scratch folder, node limit. A correction is named for a position when the build without it answers as
develop does.
"""
import collections
import json
import sys

from uci import Engine

out, nodes = sys.argv[1], sys.argv[2]
rows = [json.loads(line) for line in open(out + "/compare.jsonl")]
sample = [json.loads(line) for line in open(out + "/sample.jsonl")]
names = {"noB": "bishops", "noS": "stalemate", "noF": "fifty"}
engines = {(b, e): Engine(out + "/jars/%s.jar" % b, e) for b in ("cand", "noB", "noS", "noF")
           for e in ("classical", "nnue")}
total = collections.Counter()
low = []
for row, s in zip(rows, sample):
    position = "position fen " + s["fen"] + (" moves " + " ".join(s["moves"]) if s["moves"] else "")
    for e in ("classical", "nnue"):
        dev, cand = row["dev." + e], row["cand." + e]
        if dev == cand:
            continue
        got = {b: json.loads(json.dumps(engines[(b, e)].search(position, "go nodes " + nodes)[:2]))
               for b in ("cand", "noB", "noS", "noF")}
        assert got["cand"] == cand, (got["cand"], cand)
        who = "+".join(names[b] for b in names if got[b] == dev) or "more than one needed"
        total[(e, who)] += 1
        if row["stratum"][:3] in ("c00", "c40", "c80") or "fifty" not in who:
            low.append((row["stratum"], e, who, dev, cand))
for engine in engines.values():
    engine.close()
for k, v in sorted(total.items()):
    print(k, v)
for x in low:
    print(x)
