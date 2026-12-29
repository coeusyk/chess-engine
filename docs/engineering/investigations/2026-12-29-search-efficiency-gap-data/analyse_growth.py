"""Q1, Q2, Q3 (growth) and the counters: python -I analyse_growth.py > growth.txt

Reads runs/growth/*.jsonl and corpus/quality-meta.tsv. Bootstrap over positions, 4,000 draws, fixed seed.
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RNG = np.random.default_rng(20261229)
ARMS = ["sf19-own", "sf19-emp1", "c22k-own", "c22k-emp1", "vex-dev-classical", "vex-dev-emp1", "vex-dev-sfnet",
        "vex-090-classical", "vex-090-emp1"]
rows = {}
for a in ARMS:
    f = HERE / f"runs/growth/{a}.jsonl"
    if not f.exists():
        continue
    rows[a] = {}
    for line in f.open():
        r = json.loads(line)
        rows[a].setdefault(r["id"], {})[r["depth"]] = r
ids = [l.split("\t")[0] for l in (HERE / "corpus/growth.tsv").read_text().split("\n") if l]
fen = dict(l.split("\t") for l in (HERE / "corpus/growth.tsv").read_text().split("\n") if l)
pieces = {i: sum(c.isalpha() for c in fen[i].split()[0]) for i in ids}


def ci(x, f=np.mean):
    x = np.asarray(x, float)
    b = np.array([f(x[RNG.integers(0, len(x), len(x))]) for _ in range(4000)])
    return np.percentile(b, [2.5, 97.5])


def gm(x):
    lo, hi = np.exp(ci(np.log(x)))
    return f"{np.exp(np.mean(np.log(x))):.3f} [{lo:.3f}, {hi:.3f}]"


print("## Cumulative moves by completed depth: geometric mean over the positions that completed it (n)\n")
depths = [4, 6, 8, 10, 11, 12, 13, 14, 15, 16, 18, 20, 22, 24]
print("| Engine | " + " | ".join(map(str, depths)) + " |\n|---" * 1 + "|---" * len(depths) + "|")
for a in rows:
    cells = []
    for d in depths:
        x = [rows[a][i][d]["moves"] for i in ids if d in rows[a].get(i, {})]
        cells.append(f"{np.exp(np.mean(np.log(x))):,.0f} ({len(x)})" if len(x) >= 100 else "")
    print(f"| {a} | " + " | ".join(cells) + " |")

print("\n## Growth per ply over two depths, sqrt(M(d)/M(d-2)), geometric mean [95%]\n")
gd = [8, 10, 12, 13, 14, 15, 16, 18, 20, 22]
print("| Engine | " + " | ".join(map(str, gd)) + " |\n|---" + "|---" * len(gd) + "|")
for a in rows:
    cells = []
    for d in gd:
        x = [np.sqrt(rows[a][i][d]["moves"] / rows[a][i][d - 2]["moves"]) for i in ids if d in rows[a].get(i, {}) and d - 2 in rows[a][i]]
        cells.append(gm(x) if len(x) >= 100 else "")
    print(f"| {a} | " + " | ".join(cells) + " |")


def slope(r, lo, hi):
    """Growth per ply of one position between two amounts of work: exp of the least squares slope of log moves on depth."""
    p = [(d, np.log(v["moves"])) for d, v in r.items() if lo <= v["moves"] <= hi]
    if len(p) < 3:
        return None
    d, m = np.array(p).T
    return float(np.exp(np.polyfit(d, m, 1)[0]))


print("\n## Growth per ply by amount of work (regression per position), geometric mean [95%], median, 10th and 90th percentile\n")
bands = [(1e4, 1e5), (1e5, 1e6), (3e5, 6e6)]
print("| Engine | " + " | ".join(f"{int(a):,} to {int(b):,} moves" for a, b in bands) + " |\n|---|---|---|---|")
S = {}
for a in rows:
    cells = []
    for b in bands:
        s = {i: slope(rows[a].get(i, {}), *b) for i in ids}
        s = {i: v for i, v in s.items() if v}
        S[a, b] = s
        v = list(s.values())
        q = np.percentile(v, [50, 10, 90])
        cells.append(f"{gm(v)}, {q[0]:.2f}, {q[1]:.2f} to {q[2]:.2f} (n {len(v)})")
    print(f"| {a} | " + " | ".join(cells) + " |")

print("\n## Widespread or concentrated (Vex develop against Stockfish 19, 300,000 to 6,000,000 moves)\n")
b = bands[2]
for x, y in (("vex-dev-emp1", "sf19-own"), ("vex-dev-classical", "sf19-own"), ("vex-dev-emp1", "sf19-emp1"), ("vex-dev-emp1", "c22k-own")):
    if x not in rows or y not in rows:
        continue
    common = [i for i in S[x, b] if i in S[y, b]]
    u, v = np.log([S[x, b][i] for i in common]), np.log([S[y, b][i] for i in common])
    diff, med = u.mean() - v.mean(), np.median(u) - np.median(v)
    print(f"- {x} over {y}: mean difference of log growth {diff:.3f}, of medians {med:.3f} ({med / diff:.0%} of it), "
          f"Vex grows faster on {np.mean(u > v):.0%} of {len(common)} positions, correlation of the two {np.corrcoef(u, v)[0, 1]:.2f}")
print("\nBy pieces on the board (geometric mean of growth, 300,000 to 6,000,000 moves):\n")
print("| Engine | 26 and more | 14 to 25 | 13 and fewer |\n|---|---|---|---|")
for a in rows:
    cells = []
    for lo, hi in ((26, 32), (14, 25), (2, 13)):
        v = [s for i, s in S[a, b].items() if lo <= pieces[i] <= hi]
        cells.append(f"{gm(v)} (n {len(v)})" if len(v) > 5 else "")
    print(f"| {a} | " + " | ".join(cells) + " |")
print("\nShare of all moves to depth D held by the tenth of positions with the largest trees:\n")
for a, d in (("vex-dev-emp1", 14), ("vex-dev-classical", 14), ("c22k-own", 14), ("sf19-own", 20)):
    if a in rows:
        x = np.sort([rows[a][i][d]["moves"] for i in ids if d in rows[a].get(i, {})])[::-1]
        print(f"- {a}, depth {d}, n {len(x)}: {x[:max(1, len(x) // 10)].sum() / x.sum():.0%}")

knock = {}
for f in sorted((HERE / "runs/kgrowth").glob("*.jsonl")):
    r = {}
    for line in f.open():
        v = json.loads(line)
        r.setdefault(v["id"], {})[v["depth"]] = v
    knock[f.stem] = {i: s for i in ids if (s := slope(r.get(i, {}), *b))}
print("\n## Growth per ply of Stockfish 19 with Empyrean I with groups replaced, 300,000 to 6,000,000 moves\n")
print("Share = part of the difference in log growth between Stockfish 19 and Vex, both with Empyrean I, on the positions all three have.\n")
print("| Group | replaced alone | share | all replaced but this one | share still there |\n|---|---|---|---|---|")
lo_, hi_ = S["sf19-emp1", b], S["vex-dev-emp1", b]


def share(s):
    k = [i for i in ids if i in s and i in lo_ and i in hi_]
    part, whole = np.array([np.log(s[i] / lo_[i]) for i in k]), np.array([np.log(hi_[i] / lo_[i]) for i in k])
    draw = RNG.integers(0, len(k), (4000, len(k)))
    q = np.percentile(part[draw].mean(1) / whole[draw].mean(1), [2.5, 97.5])
    return f"{part.mean() / whole.mean():.0%} [{q[0]:.0%}, {q[1]:.0%}] (n {len(k)})"


print(f"| none | {gm(list(lo_.values()))} | 0% | | |\n| all | {gm(list(knock['ko-all'].values()))} | {share(knock['ko-all'])} | | |")
for g in sorted(a[3:] for a in knock if a.startswith("ko-") and a != "ko-all"):
    k, o = knock["ko-" + g], knock["but-" + g]
    print(f"| {g} | {gm(list(k.values()))} | {share(k)} | {gm(list(o.values()))} | {share(o)} |")
print(f"| Vex develop with Empyrean I | {gm(list(hi_.values()))} | 100% | | |")

print("\n## Develop over v0.9.0, moves to the same depth, geometric mean of the ratio per position [95%]\n")
print("| Evaluator | 8 | 10 | 12 | 13 | 14 | 15 |\n|---|---|---|---|---|---|---|")
for e in ("classical", "emp1"):
    a, c = rows.get("vex-dev-" + e, {}), rows.get("vex-090-" + e, {})
    cells = []
    for d in (8, 10, 12, 13, 14, 15):
        x = [a[i][d]["moves"] / c[i][d]["moves"] for i in ids if d in a.get(i, {}) and d in c.get(i, {})]
        cells.append(f"{gm(x)} (n {len(x)})" if len(x) > 50 else "")
    print(f"| {e} | " + " | ".join(cells) + " |")

print("\n## Counters at the last completed depth before 1,000,000 moves, mean over positions\n")
last = {a: {i: max((v for v in r.values() if v["moves"] <= 1e6), key=lambda v: v["moves"], default=None) for i, r in rows[a].items()} for a in rows}
cols = [
    ("moves by quiescence, % of moves", lambda r: 100 * r["mk_qs"] / r["moves"]),
    ("below failed root passes, %", lambda r: 100 * r["in_asp_fail"] / r["moves"]),
    ("below moves tried before the cutting move, %", lambda r: 100 * r["ord_waste"] / r["moves"]),
    ("below null searches that failed, %", lambda r: 100 * r["in_null_fail"] / r["moves"]),
    ("below null searches that cut, %", lambda r: 100 * r["in_null_cut"] / r["moves"]),
    ("below full depth repeats after a reduction, %", lambda r: 100 * r["in_lmr_re"] / r["moves"]),
    ("below full window repeats, %", lambda r: 100 * r["in_pvs_re"] / r["moves"]),
    ("below singular searches, %", lambda r: 100 * r["in_sing"] / r["moves"]),
    ("below ProbCut, %", lambda r: 100 * r["in_pc"] / r["moves"]),
    ("root passes per iteration", lambda r: r["n_pass"] / r["depth"]),
    ("cut on the first move, % of cuts", lambda r: 100 * r["n_cut1"] / max(1, r["n_cut"])),
    ("moves made per failing low loop", lambda r: r["all_children"] / max(1, r["n_all"])),
    ("reduced searches, % of main moves", lambda r: 100 * r["n_lmr"] / r["mk_main"]),
    ("plies per reduction", lambda r: r["lmr_plies"] / max(1, r["n_lmr"])),
    ("reduced searches repeated, %", lambda r: 100 * r["n_lmr_re"] / max(1, r["n_lmr"])),
    ("table cutoffs per main search call, %", lambda r: 100 * r["tt_cut"] / r["calls_main"]),
    ("table cutoffs per quiescence call, %", lambda r: 100 * r["tt_qs_cut"] / max(1, r["calls_qs"])),
    ("static cut (reverse futility) per main call, %", lambda r: 100 * r["x_rfp"] / r["calls_main"]),
    ("static evaluations per move", lambda r: r["evals"] / r["moves"]),
    ("of these, position already in the table, %", lambda r: 100 * r["evals_known"] / max(1, r["evals"])),
    ("plies of extension per 100 main calls", lambda r: 100 * r["ext_plies"] / r["calls_main"]),
    ("plies taken off outside late move reduction per 100 main calls", lambda r: 100 * r["ext_neg"] / r["calls_main"]),
    ("depth completed", lambda r: r["depth"]),
]
print("| | " + " | ".join(rows) + " |\n|---" + "|---" * len(rows) + "|")
for name, f in cols:
    print(f"| {name} | " + " | ".join(f"{np.mean([f(r) for r in last[a].values() if r]):.2f}" for a in rows) + " |")

print("\n## Moves made per zero window loop that fails low, by remaining depth (totals at the same rows)\n")
print("| Remaining depth | " + " | ".join(rows) + " |\n|---" + "|---" * len(rows) + "|")
for d in list(range(1, 13)):
    cells = []
    for a in rows:
        n = sum(r["loop_d"][d] for r in last[a].values() if r)
        m = sum(r["child_d"][d] for r in last[a].values() if r)
        cells.append(f"{m / n:.1f}" if n > 200 else "")
    print(f"| {d} | " + " | ".join(cells) + " |")
print("\n## Speed on this shared WSL host, exploratory only: median moves per second over positions at the last row\n")
for a in rows:
    v = [max(r.values(), key=lambda x: x["moves"]) for r in rows[a].values()]
    print(f"- {a}: {np.median([x['moves'] / x['ns'] * 1e9 for x in v]):,.0f}")
