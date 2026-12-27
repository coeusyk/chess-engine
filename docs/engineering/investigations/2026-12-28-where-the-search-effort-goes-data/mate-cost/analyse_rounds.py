"""Comparisons across rounds. python3 -I analyse_rounds.py RUN_DIR... (all downloaded run directories, round 1 first).
Prints the move clip against off and the node clip, the churn of the two unmerged rules without and with the clip,
and the exactness check. Light: stdlib only."""
import collections
import json
import math
import pathlib
import sys

screen, exact = collections.defaultdict(dict), collections.defaultdict(dict)
for run in sys.argv[1:]:
    for f in sorted(pathlib.Path(run).rglob("*.jsonl")):
        mode, arm, ev, _ = f.stem.split("-")
        target = screen[arm, ev] if mode == "screen" else exact[arm] if mode == "exact" else None
        if target is not None:
            target.update({r["id"]: r for r in map(json.loads, f.read_text().split("\n")[:-1])})


def found(r):
    return r.get("kind") == "mate" and r["value"] > 0


def gmean(x):
    return math.exp(sum(map(math.log, x)) / len(x))


for ev in ("classical", "nnue"):
    off = screen["off", ev]
    known = [i for i, r in off.items() if r["mate"]]
    for a, b in (("checks", "off"), ("checks", "noq"), ("nt", "off"), ("nt+mdp", "noq"), ("lq", "off"), ("lq+mdp", "noq")):
        x, y = screen[a, ev], screen[b, ev]
        if not x or not y:
            continue
        both = [i for i in known if found(x[i]) and found(y[i])]
        print(ev, a, "against", b, "found", sum(found(x[i]) for i in known), "gained",
              sum(found(x[i]) and not found(y[i]) for i in known), "lost", sum(found(y[i]) and not found(x[i]) for i in known),
              "mate iteration ratio %.3f" % gmean([x[i]["mate_iter_entries"] / y[i]["mate_iter_entries"] for i in both]))
if exact:
    ids = [i for i in exact["off"] if all(found(exact[a].get(i, {})) for a in exact)]
    print("exactness: found by all arms", len(ids), "same distance",
          sum(len({exact[a][i]["value"] for a in exact}) == 1 for i in ids))
    for a in exact:
        print("  ", a, "rows", len(exact[a]), "mates", sum(map(found, exact[a].values())))
        if a != "off":
            print("     calls to proof / off %.3f" % gmean(
                [exact[a][i]["mate_entries_total"] / exact["off"][i]["mate_entries_total"] for i in ids]))
