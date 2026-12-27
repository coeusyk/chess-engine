"""Criterion (c) from the rows of the screen shards. python3 -I lab/screen.py RUN_DIR"""
import collections
import glob
import json
import math
import sys

rows = [json.loads(x) for f in glob.glob(f"{sys.argv[1]}/**/rows-*.jsonl", recursive=True) for x in open(f)]
by = {(x["a"], x["e"], x["i"]): x for x in rows}


def p_two_sided(a, b):
    n = a + b
    return 1.0 if not n else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n)


for e in ("classical", "nnue"):
    ids = sorted(i for a, ev, i in by if a == "dev" and ev == e)
    for a in ("dev", "pc200", "pc320"):
        mine = [by[(a, e, i)] for i in ids]
        print(f"{e} {a}: n {len(mine)} played {sum(x['played'] for x in mine)} reported "
              f"{sum(x['k'] == 'mate' and x['v'] > 0 for x in mine)} checks {dict(collections.Counter(x['c'] for x in mine))}")
        if a == "dev":
            continue
        for label, key in (("played", lambda x: x["played"]), ("reported", lambda x: x["k"] == "mate" and x["v"] > 0)):
            lost = [i for i in ids if key(by[("dev", e, i)]) and not key(by[(a, e, i)])]
            gained = [i for i in ids if not key(by[("dev", e, i)]) and key(by[(a, e, i)])]
            print(f"  {label}: lost {len(lost)} gained {len(gained)} sign p {p_two_sided(len(lost), len(gained)):.4f}")
        short = [x for x in mine if "again_played" in x]
        print(f"  mate<=3 played by dev and not at 1M: {len(short)}, still not at 10M: "
              f"{[(x['i'], x['mate'], x['again_m']) for x in short if not x['again_played']]}")
