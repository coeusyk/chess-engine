# Lead's own recount of the mate screens of the ply 109 study, straight from the rows. Run in this folder: python3 recount.py
# The screen is the positions with a known mate. Found means a mate score for the side to move with a legal move.
import glob, json, math

def load(tag):
    rows = [json.loads(l) for f in sorted(glob.glob(f"diag/screen/{tag}-[0-9].jsonl")) for l in open(f)]
    assert len(rows) == len({r["id"] for r in rows}), tag
    return {r["id"]: r for r in rows if r["mate"] is not None}

def sign(a, b):
    m, k = a + b, min(a, b)
    return min(1.0, 2 * sum(math.comb(m, i) for i in range(k + 1)) / 2 ** m)

found = lambda r: r["kind"] == "mate" and r["value"] > 0 and r["legal"]
for ev in ("classical", "nnue"):
    base = load(f"develop-s0-{ev}")
    print(ev, "known mates", len(base), "develop finds", sum(map(found, base.values())))
    for v in ("v0", "v1", "v2"):
        cand = load(f"{v}-s0-{ev}")
        assert set(cand) == set(base)
        lost = [i for i in base if found(base[i]) and not found(cand[i])]; gained = [i for i in base if found(cand[i]) and not found(base[i])]
        short = [i for i in lost if abs(base[i]["mate"]) <= 3]
        print(f"  {v}: finds {sum(map(found, cand.values()))}, lost {len(lost)}, gained {len(gained)}, p {sign(len(lost), len(gained)):.2g}, newly missed in 3 or less {short}, illegal {sum(not r['legal'] for r in cand.values())}")
