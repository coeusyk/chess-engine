"""decide.py DIR LABEL REF ... : paired mean differences with two-sided 95 percent intervals (t), wins, games above 60 plies.

Cost of a game: its plies, 101 for a win that was not converted. For kbnk also the closest distance to mate that was reached
(the lowest distance on record, 0 for a mate).
"""
import json
import math
import statistics as st
import sys
from pathlib import Path


def t975(df):
    """The 97.5 percent point of Student's t, Cornish-Fisher expansion, good to 0.001 from 20 degrees of freedom on."""
    z = 1.959964
    return z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)


def load(d, label):
    return {r["fen"]: r for r in map(json.loads, (Path(d) / f"{label}.jsonl").open())}


won = lambda r: r["result"] == "completed win"
cost = lambda r: r["plies"] if won(r) else 101
near = lambda r: 0 if won(r) else min(r["dtz"])


def compare(a, b, f):
    d = [f(a[x]) - f(b[x]) for x in b if x in a]
    m, h = st.mean(d), t975(len(d) - 1) * st.stdev(d) / math.sqrt(len(d))
    return len(d), m, m - h, m + h


if __name__ == "__main__":
    d, label, refs = sys.argv[1], sys.argv[2], sys.argv[3:]
    a = load(d, label)
    print(f"{d} {label}: won {sum(map(won, a.values()))} of {len(a)}, mean cost {st.mean(map(cost, a.values())):.1f}, above 60 plies {sum(cost(r) > 60 for r in a.values())}")
    for ref in refs:
        b = load(d, ref)
        for name, f in (("cost", cost), ("closest", near)) if "kbnk" in d else (("cost", cost),):
            n, m, lo, hi = compare(a, b, f)
            print(f"   minus {ref:10s} {name:8s} n {n} {m:+.2f} [{lo:+.2f}, {hi:+.2f}]"
                  + (f" | wins lost {sum(won(b[x]) and not won(a[x]) for x in b if x in a)}, gained {sum(won(a[x]) and not won(b[x]) for x in b if x in a)}; {ref} above 60: {sum(cost(r) > 60 for r in b.values())}" if name == "cost" else ""))
