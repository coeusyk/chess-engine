"""Mating moves played and mates reported, candidate against develop. python3 lab/mates_report.py RUN_DIR"""
import glob
import json
import sys
from math import comb

rows = {(x["a"], x["e"], x["i"]): x for p in glob.glob(f"{sys.argv[1]}/**/mates-*.jsonl", recursive=True)
        for x in map(json.loads, open(p))}
ids = sorted({k[2] for k in rows})
print("positions", len(ids), "rows", len(rows))


def sign(g, lost):
    n = g + lost
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(g, lost) + 1)) / 2 ** n)


for e in ("classical", "nnue"):
    for name, f in (("played", lambda x: x["played"]), ("reported", lambda x: x["k"] == "mate" and x["v"] > 0)):
        pairs = [(f(rows["cand", e, i]), f(rows["dev", e, i])) for i in ids]
        g, lost = sum(c and not d for c, d in pairs), sum(d and not c for c, d in pairs)
        print(f"MATE {e} {name}: develop {sum(d for _, d in pairs)} candidate {sum(c for c, _ in pairs)} "
              f"gained {g} lost {lost} p {sign(g, lost):.3g}")
    short = [rows["cand", e, i] for i in ids if rows["cand", e, i]["mate"] <= 3 and rows["dev", e, i]["played"]
             and not rows["cand", e, i]["played"]]
    print(f"SHORT {e}: mates in 3 or less newly missed {len(short)}: "
          + " ".join(f"{x['id']}(#{x['mate']}{'' if x.get('again_played') else ', still missed at 10M'})" for x in short))
    print(f"MOVES {e}: best move changed on {sum(rows['cand', e, i]['m'] != rows['dev', e, i]['m'] for i in ids)}")
