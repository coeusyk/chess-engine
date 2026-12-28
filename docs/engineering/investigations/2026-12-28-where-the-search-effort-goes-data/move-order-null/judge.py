"""Rule R on round 2: python3 -I judge.py RUNDIR. A candidate is systematically slower on a position when its median
entries over nine fresh move orders are at least k times develop's median over orders 101 to 109. Group B is develop again
(orders 111 to 119) and gives the false alarm rate. An unreached mate counts as the cap."""
import glob
import statistics
import sys

rows = {}
for f in glob.glob(sys.argv[1] + "/**/held-*.tsv", recursive=True):
    for line in open(f):
        label, seed, ev, pos, entries = line.rstrip("\n").split("\t")[:5]
        cap = {"ply109": 100_000_000, "p1": 600_000_000, "p2": 600_000_000}.get(pos, 30_000_000)
        rows.setdefault((ev, pos), {}).setdefault(label, {})[int(seed)] = int(entries) if entries else cap

fresh = lambda d: [v for s, v in d.items() if s != 0]
ratio = lambda p, v: statistics.median(fresh(p[v])) / statistics.median(fresh(p["base"]))
held = {k: p for k, p in rows.items() if k[1] not in ("ply109", "p1", "p2")}
incomplete = [k for k, p in held.items() if any(len(fresh(p.get(v, {}))) != 9 for v in ("base", "baseB", "nt", "lq", "ntall"))]
print("positions", len(held), "incomplete", len(incomplete))
for k in (2, 3, 4):
    for v in ("baseB", "lq", "nt", "ntall"):
        slow = [p for p in held if ratio(held[p], v) >= k]
        fast = [p for p in held if ratio(held[p], v) <= 1 / k]
        print(f"k={k} {v:5} slower {len(slow)} of {len(held)} faster {len(fast)}"
              + (f"  {[(e[:1], i, round(ratio(held[(e, i)], v), 1)) for e, i in slow]}" if k >= 3 and slow else ""))
if all(0 in p["base"] for p in held.values()):
    print("single order (unpermuted) >= 4x on the same positions:")
    for v in ("lq", "nt", "ntall"):
        print(f"  {v:5} {sum(p[v][0] >= 4 * p['base'][0] for p in held.values())} of {len(held)}")
    print("single fresh order >= 4x the unpermuted develop, share of all draws:")
    for v in ("base", "baseB", "lq", "nt", "ntall"):
        draws = [x >= 4 * p["base"][0] for p in held.values() for x in fresh(p[v])]
        print(f"  {v:5} {sum(draws)}/{len(draws)} = {sum(draws) / len(draws):.3f}")
spread = sorted(max(fresh(p["base"])) / min(fresh(p["base"])) for p in held.values())
print(f"develop max/min over nine orders: median {spread[len(spread) // 2]:.1f}, q90 {spread[int(.9 * len(spread))]:.1f}")
ply = next((p for k, p in rows.items() if k[1] == "ply109"), None)
if ply:
    for v in ("base", "baseB", "lq", "nt", "ntall"):
        print(f"ply109 {v:5} median ratio {ratio(ply, v):.2f} unpermuted {ply[v].get(0)} "
              f"unreached {sum(x == 100_000_000 for x in ply[v].values())}")


def p_greater(a, b):
    """Exact one-sided rank test: chance that a random split of the pooled costs gives the first group a rank sum at
    least as large as observed (ties take mid ranks)."""
    pooled = sorted(a + b)
    rank = {v: pooled.index(v) + (pooled.count(v) + 1) / 2 for v in set(pooled)}
    doubled = [int(2 * rank[v]) for v in pooled]
    ways = [{} for _ in range(len(a) + 1)]
    ways[0][0] = 1
    for r in doubled:
        for n in range(len(a), 0, -1):
            for s, c in ways[n - 1].items():
                ways[n][s + r] = ways[n].get(s + r, 0) + c
    seen = sum(int(2 * rank[v]) for v in a)
    return sum(c for s, c in ways[len(a)].items() if s >= seen) / sum(ways[len(a)].values())


print("\n== rule S: median ratio >= 3 and rank test p <= 0.01")
for v in ("baseB", "lq", "nt", "ntall"):
    fired = [(e[:1], i, round(ratio(held[(e, i)], v), 1)) for e, i in held
             if ratio(held[(e, i)], v) >= 3 and p_greater(fresh(held[(e, i)][v]), fresh(held[(e, i)]["base"])) <= .01]
    faster = sum(ratio(held[(e, i)], v) <= 1 / 3 and p_greater(fresh(held[(e, i)]["base"]), fresh(held[(e, i)][v])) <= .01
                 for e, i in held)
    low = sum(p_greater(fresh(p[v]), fresh(p["base"])) <= .01 for p in held.values())
    print(f"{v:5} slower {len(fired)} of {len(held)} {fired} faster {faster} | rank test alone {low}")

for pid in ("p1", "p2"):
    p = next((q for k, q in rows.items() if k[1] == pid), None)
    for v in ("baseB", "lq", "nt", "ntall") if p else ():
        pv = p_greater(fresh(p[v]), fresh(p["base"]))
        print(f"{pid} {v:5} median ratio {ratio(p, v):.2f} p {pv:.5f} fires {ratio(p, v) >= 3 and pv <= .01}"
              f" | orders over 3x develop's median {sum(x > 3 * statistics.median(fresh(p['base'])) for x in fresh(p[v]))} of 9")
