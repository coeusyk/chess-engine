"""How far above beta the verification of each audited cut ended. python3 -I lab/margins.py RUN_DIR"""
import glob
import json
import sys

RULES = ("probcut", "nmp", "rfp")
for f in sorted(glob.glob(f"{sys.argv[1]}/**/audit-*.json", recursive=True)):
    rows = json.load(open(f))
    for arm, rule in (("pc200", 0), ("dev", 1), ("dev", 2)):
        mine = [x for x in rows if x["arm"] == arm and x["rule"] == rule]
        cp = sorted(x["score"] - x["beta"] for x in mine if x["kind"] == "cp")
        q = [cp[int(k * (len(cp) - 1))] for k in (0, 0.01, 0.05, 0.25, 0.5, 0.75)]
        short = sum(x["reached"] < x["d"] for x in mine)
        print(f.split("/")[-1], RULES[rule], "n", len(mine), "mate", len(mine) - len(cp), "score-beta min/1%/5%/25%/50%/75%", q,
              "within 50cp of beta", sum(v < 50 for v in cp), "stopped before d", short,
              "positions", len({x["pos"] for x in mine}))
