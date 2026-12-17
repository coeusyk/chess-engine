"""Description only: which parts of R and K carry the gain. Usage: split.py <dir> <labels.tsv> <base>"""
import sys

src = open(sys.argv[1] + "/families.py").read().split("e0 = heldout")[0]
exec(src)
groups = {
    "R material": ["matP", "matN", "matB", "matR", "matQ"], "R mobility": ["mobN", "mobB", "mobR", "mobQ"],
    "R king terms": ["shield2", "shield3", "kopen", "khalf", "safety"], "R king centre": ["kcentre"],
    "R pair, files, 7th": ["bpair", "rook7", "ropen", "rsemi"], "R outpost": ["outpost"],
    "R pawns": ["conn", "iso", "dbl"], "R passers": ["pas23", "pas4", "pas5", "pas6", "pas7", "blocked", "rbehind"], "R hanging": ["hang"],
    "K safe checks": ["checkN", "checkB", "checkR", "checkQ"], "K zone and ring": ["queenZone", "multi", "ringHits", "weakRing", "weakRing2"],
    "K storm": ["storm"], "K checks + multi": ["checkN", "checkB", "checkR", "checkQ", "multi"],
    "K checks + multi + ring": ["checkN", "checkB", "checkR", "checkQ", "multi", "ringHits", "weakRing"],
    "M low mobility": ["lowN", "lowB", "lowR", "lowQ"], "M outposts": ["outN", "outB"], "M bishop colour": ["badB", "badBlocked"],
}
e0 = heldout("")
for g, ns in groups.items():
    k = "x" + g
    fam[k] = [i for i, n in enumerate(names[1:]) if n[0] == g[0] and n[2:] in ns]
    assert len(fam[k]) == len(ns), g
    d = e0 - heldout([k])
    lo, hi = ci(d)
    w = train(design([k]), t); m = len(fam[k])
    print(f"{g:26s} {1e6*d.mean():+7.1f}e-6 [{lo:+.0f}, {hi:+.0f}]  " + " ".join(f"{names[1+i][2:]} {w[2+j]/sd[i]:+.0f}/{w[2+m+j]/sd[i]:+.0f}" for j, i in enumerate(fam[k])))
