"""The complete measurement of #601, #603 against #603 with the 200 ms reserve.   python3 -I clock_compare.py OLD_DIR NEW_DIR"""
import json, statistics as st, sys
def load(d, n): return [json.loads(l) for l in open(f"{d}/{n}.jsonl")]
def side_ends(g, base, lag):
    """Clock of each side after its recorded moves, and ms searched in the moves that began with less than 1.65 s."""
    for used in g["used"]:
        clock, late = base, 0.0
        for u in used:
            if clock < 1650: late += u
            clock -= u + lag
        yield clock, late, len(used), sum(used)
print("setting              games  out of time old -> new   moves of the first five      least clock kept by a side in time   ms searched below 1.65 s, median   searched in all, median")
for e in ("classical", "empyrean"):
    for base, n in ((10, 24), (60, 18)):
        for lag in (0, 10, 20):
            name = f"{e}-{base}s-lag{lag}"; row = []
            for d in sys.argv[1:3]:
                G = load(d, name); assert len(G) == n, (name, len(G))
                out = sorted(g["moves"] for g in G if g["end"] not in ("over", "moves", "length", "limit") and "time" in g["end"] or g["end"] == "flag")
                S = [s for g in G for s in side_ends(g, base * 1000, lag)]
                long = [s for s in S if s[2] >= 60]
                row.append((out, min((s[0] for s in S if s[0] >= 0), default=0), st.median(s[1] for s in long) if long else 0, st.median(s[3] for s in long) if long else 0, {g["end"] for g in G}))
            a, b = row
            print(f"{name:20} {n:5}  {len(a[0]):3} -> {len(b[0]):3}   {str(a[0][:5]):28} {str(b[0][:5]):28} {a[1]:6.0f} -> {b[1]:6.0f}   {a[2]:6.0f} -> {b[2]:6.0f}   {a[3]:8.0f} -> {b[3]:8.0f}  {sorted(a[4] | b[4])}")
