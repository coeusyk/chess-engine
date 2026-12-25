"""Recompute the numbers of ../2026-12-25-mate-verification.md from the files in this folder. No engine is needed."""
import csv
import math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rows(name):
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def expect(label, got, want):
    assert got == want, f"{label}: {got} is not {want}"
    print("ok", label, got)


# Production bench: sums, parity with the switch off, positions that change
for evaluator, sums, changed in (("classical", (4393349, 4393349, 4387839, 4668230, 4256298), (0, 0, 4, 31, 7)),
                                 ("empyrean-1", (4511289, 4511289, 4660948, 4865861, 4560488), (0, 0, 7, 31, 8))):
    bench = [[int(v) for k, v in r.items() if k not in ("hash MB", "evaluator", "position", "source on develop")]
             for r in rows("bench-nodes.tsv") if r["evaluator"] == evaluator and r["hash MB"] == "16"]
    expect(f"bench {evaluator} nodes", tuple(map(sum, zip(*bench))), sums)
    expect(f"bench {evaluator} positions changed", tuple(sum(p[0] != p[i] for p in bench) for i in range(5)), changed)

for r in rows("bench-nodes.tsv"):
    assert r["hash MB"] == "64" or r["develop"] == r["candidate"] or r["source on develop"] == "yes", r
print("ok only bench positions with a source on develop change")
for evaluator in ("classical", "empyrean-1"):
    large = [r for r in rows("bench-nodes.tsv") if r["evaluator"] == evaluator and r["hash MB"] == "64"]
    base = sum(int(r["develop"]) for r in large)
    print(f"   bench {evaluator} with 64 MB:", ", ".join(f"{k} {100 * sum(int(r[k]) for r in large) / base - 100:+.2f} %" for k in ("candidate", "conservative guard")))

# Diagnostic counters: nothing unproven is left
counters = {r["counter"]: r for r in rows("counters.tsv")}
expect("sources on develop", [counters["sources, claim"][f"develop mixed-200k {e}"] for e in ("classical", "empyrean-1")], ["89", "222"])
for name, r in counters.items():
    if ("unproven" in name or name == "sources, claim") and "without unproven" not in name or "TWICE" in name:
        assert all(v in ("0", "") for k, v in r.items() if k.startswith("candidate")), name
print("ok no unproven counter and no move searched twice with the correction")

# Cost of the second passes. The budget is searches times nodes per search.
for r in rows("verification-cost.tsv"):
    budget = int(r["searches"]) * (1_000_000 if "1m" in r["run"] else 200_000)
    print(f"   {r['run']} {r['evaluator']}: {r['passes']} passes, {r['cost total']} entries, "
          f"{100 * int(r['cost total']) / budget:.4f} % of the budget, largest {r['cost max']}, "
          f"worst search {100 * int(r['largest total of one search']) * int(r['searches']) / budget:.2f} %")
expect("passes in all runs", sum(int(r["passes"]) for r in rows("verification-cost.tsv")), 21983)
expect("nested passes", sum(int(r["nested"]) for r in rows("verification-cost.tsv")), 33)

# Verdicts of the solver in the tree and at the root
claims = Counter()
for r in rows("claims-proved.tsv"):
    claims[r["claims"].split(",")[0], r["evaluator"], r["verdict"]] += int(r["distinct claims"])
expect("claims of the correction", {k[1:]: v for k, v in claims.items() if k[0] == "correction"}, {("classical", "TRUE"): 4296763, ("empyrean-1", "TRUE"): 4501664})
expect("unsupported claims of develop", {k[1:]: v for k, v in claims.items() if k[0] == "develop"},
       {("classical", "FALSE"): 49, ("classical", "TRUE"): 21, ("empyrean-1", "FALSE"): 127, ("empyrean-1", "TRUE"): 46})
expect("root claims", dict(Counter(r["verdict"] for r in rows("root-claims.tsv"))), {"TRUE": 802, "UNCHECKED": 28})


# Known mates
def sign(a, b):
    return 1.0 if a + b == 0 else min(1.0, 2 * sum(math.comb(a + b, k) for k in range(min(a, b) + 1)) / 2 ** (a + b))


def found(score):
    kind, value = score.split()
    return kind == "mate" and int(value) > 0


for evaluator, want in (("classical", {"develop": 730, "candidate": 729, "guard": 734}), ("empyrean-1", {"develop": 771, "candidate": 769, "guard": 769})):
    mates = [r for r in rows("tactical-1m.tsv") if r["evaluator"] == evaluator and r["known mate"] != "-"]
    expect(f"known mates {evaluator}", {a: sum(found(r[f"{a} score"]) for r in mates) for a in want}, want)
    for arm in ("candidate", "guard"):
        lost = [r["id"] for r in mates if found(r["develop score"]) and not found(r[f"{arm} score"])]
        gained = [r["id"] for r in mates if not found(r["develop score"]) and found(r[f"{arm} score"])]
        print(f"   {arm}: lost {len(lost)}, gained {len(gained)}, sign test p = {sign(len(lost), len(gained)):.2f}", lost if arm == "candidate" else "")
deep = rows("tactical-10m.tsv")
expect("searched again at 10,000,000 nodes", dict(Counter(r["evaluator"] for r in deep)), {"classical": 33, "empyrean-1": 29})
expect("mates in 3 or less found by one side only", [r["id"] for r in deep if int(r["known mate"]) <= 3 and found(r["develop score"]) != found(r["candidate score"])], [])

# Depth 10 on the late positions
for evaluator in ("classical", "empyrean-1"):
    late = [r for r in rows("fixed-depth-late-a.tsv") if r["evaluator"] == evaluator]
    for arm in ("candidate", "guard"):
        base, other = [int(r["develop nodes"]) for r in late], [int(r[f"{arm} nodes"]) for r in late]
        print(f"   depth 10 {evaluator} {arm}: nodes {sum(other) / sum(base):.4f}, same count {sum(a == b for a, b in zip(base, other))} of {len(late)}, "
              f"move differs {sum(r['develop move'] != r[f'{arm} move'] for r in late)}, score differs {sum(r['develop score'] != r[f'{arm} score'] for r in late)}")
print("all checks passed")
