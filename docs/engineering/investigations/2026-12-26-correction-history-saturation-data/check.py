"""Recomputes the numbers of the record from the tables in this folder and applies both decision rules.
Standard library only, no engine. Run: python3 check.py"""
import csv
import random
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVALUATORS = ("classical", "empyrean")


def table(name):
    with open(HERE / name, newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


@lru_cache(maxsize=None)
def resamples(n):
    rng = random.Random(1)
    return tuple(tuple(rng.randrange(n) for _ in range(n)) for _ in range(4000))


def mean(xs):
    return sum(xs) / len(xs)


def paired(a, b):
    """Mean of the per position differences a - b and its 95 percent bootstrap interval over positions."""
    d = [a[p] - b[p] for p in sorted(a)]
    boot = sorted(sum([d[i] for i in idx]) / len(d) for idx in resamples(len(d)))
    return mean(d), boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot))]


def show(name, value, interval):
    print(f"  {name:34} {value:7.2f}  [{interval[0]:+6.2f}, {interval[1]:+6.2f}]")


# ---------------------------------------------------------------- follow-up: does the index carry information

def follow_up():
    rows = table("study2-positions.tsv")
    variants = [c.split(":")[0] for c in rows[0] if c.endswith(":abs")]
    cells = {}
    for row in rows:
        cell = cells.setdefault((row["evaluator"], row["tree"], row["subset"]), {v: {} for v in variants})
        for v in variants:
            cell[v][int(row["position"])] = int(row[f"{v}:abs"]) / int(row["reads"])
    difference = {}
    for (ev, tree, subset), cell in sorted(cells.items()):
        here = [r for r in rows if (r["evaluator"], r["tree"], r["subset"]) == (ev, tree, subset)]
        print(f"\n{ev} tree {tree} {subset}: {len(here)} positions, {sum(int(r['reads']) for r in here)} reads")
        for v in variants:
            signed = mean([int(r[f"{v}:signed"]) / int(r["reads"]) for r in here])
            corr = mean([int(r[f"{v}:corr"]) / int(r["reads"]) for r in here])
            print(f"    {v:17} M1 {mean(list(cell[v].values())):7.2f}  signed {signed:+7.1f}  |c| {corr:5.1f}")
        for v in variants:
            if v != "present":
                difference[ev, tree, subset, v] = paired(cell["present"], cell[v])
                show(f"present - {v}", difference[ev, tree, subset, v][0], difference[ev, tree, subset, v][1:])
        kinds = sorted({r["kind"] for r in here})
        for kind in kinds:
            ids = [int(r["position"]) for r in here if r["kind"] == kind]
            print(f"    {kind:11} " + "  ".join(f"{v} {mean([cell[v][p] for p in ids]):.1f}" for v in variants))

    def beats(ev, control):
        value, _, high = difference[ev, "P", "near", control]
        return value <= -0.5 and high < 0 and difference[ev, "N", "near", control][0] < 0

    controls = ("global", "shuffled")
    if all(beats(ev, c) for ev in EVALUATORS for c in controls):
        verdict = "information"
    elif all(difference[ev, "P", "near", c][1] > -0.5 for ev in EVALUATORS for c in controls):
        verdict = "none"
    else:
        verdict = "undecided"
    print("\nfollow-up verdict:", verdict, {f"{ev} {c}": beats(ev, c) for ev in EVALUATORS for c in controls})

    print("\nreads at a limit, present rule, tree P")
    capped = table("study2-table.tsv")
    for ev in EVALUATORS:
        for label, key in (("all", None), ("side white", ("side", "white")), ("side black", ("side", "black"))) + tuple(
                (k, ("kind", k)) for k in sorted({r["kind"] for r in capped})):
            chosen = [r for r in capped if r["evaluator"] == ev and (key is None or r[key[0]] == key[1])]
            reads = sum(int(r["reads"]) for r in chosen)
            plus = sum(int(r["at_plus_32"]) for r in chosen)
            minus = sum(int(r["at_minus_32"]) for r in chosen)
            print(f"  {ev:9} {label:11} at a limit {100 * (plus + minus) / reads:5.1f} %, of those at +32 "
                  f"{100 * plus / (plus + minus):5.1f} % and at -32 {100 * minus / (plus + minus):5.1f} %")
    return verdict, difference


# ---------------------------------------------------------------- first study: is there a repair

def first_study():
    rows = table("study1-positions.tsv")
    names = list(rows[0])
    variants = names[names.index("reads") + 1:names.index("outcomes")]
    m1, m2 = {}, {}
    for row in rows:
        key = row["evaluator"], row["tree"], row["split"]
        for v in variants:
            m1.setdefault(key, {x: {} for x in variants})[v][int(row["position"])] = int(row[v]) / int(row["reads"])
            m2.setdefault(key, {x: {} for x in variants})[v][int(row["position"])] = int(row["m2:" + v]) / int(row["outcomes"])
    chosen = {family: min((v for v in variants if v.startswith(family)), key=lambda v: mean(
        [mean(list(m1[ev, "P", "fit"][v].values())) for ev in EVALUATORS])) for family in ("decay", "repair")}
    print("\n\nfirst study, chosen on the fit positions:", chosen)
    difference = {}
    for ev in EVALUATORS:
        for tree in "PN":
            cell = m1[ev, tree, "held"]
            print(f"\n{ev} tree {tree}: {len(cell['none'])} held out positions")
            for v in variants:
                for other in ("none", "present", "const"):
                    difference[ev, tree, v, other] = paired(cell[v], cell[other])
                print(f"    {v:12} M1 {mean(list(cell[v].values())):7.2f}  "
                      + "  ".join(f"- {o} {difference[ev, tree, v, o][0]:+6.2f} "
                                  f"[{difference[ev, tree, v, o][1]:+6.2f}, {difference[ev, tree, v, o][2]:+6.2f}]"
                                  for o in ("none", "present", "const")))

    def beats(v, w, ev):
        value, _, high = difference[ev, "P", v, w]
        return value <= -1.0 and high < 0 and difference[ev, "N", v, w][0] < 0

    def m2_gap(v, ev):
        cell = m2[ev, "P", "held"]
        return mean([cell[v][p] - cell["present"][p] for p in cell[v]])

    order = ["nomate", "quiet", "bounds", chosen["decay"], "colour", "legit", chosen["repair"]]
    qualify = [v for v in order if all(beats(v, "present", ev) and beats(v, "none", ev) and m2_gap(v, ev) <= 1.0
                                       for ev in EVALUATORS)]
    benign = not qualify and all(beats("present", "none", ev) for ev in EVALUATORS)
    print("\nfirst study: qualifying", qualify, "| benign", benign)

    counts = {(r["evaluator"], r["counter"]): int(r["count"]) for r in table("study1-table.tsv")}
    for ev in EVALUATORS:
        reads, writes = counts[ev, "reads"], counts[ev, "writes"]
        print(f"{ev}: {reads} reads, at a limit {100 * counts[ev, 'read_saturated'] / reads:.1f} %, after the opposite limit "
              f"{100 * counts[ev, 'read_saturated_after_opposite_limit'] / reads:.1f} %, {writes} updates, without "
              f"direction {100 * counts[ev, 'writes_without_direction'] / writes:.1f} %")
    return benign, difference


# ---------------------------------------------------------------- the numbers the record quotes

failures = 0


def expect(what, got, want):
    global failures
    failures += got != want
    print("ok  " if got == want else "FAIL", what + ":", got, "" if got == want else f"(record: {want})")


def capped_share(ev):
    rows = [r for r in table("study2-table.tsv") if r["evaluator"] == ev]
    reads, plus, minus = (sum(int(r[k]) for r in rows) for k in ("reads", "at_plus_32", "at_minus_32"))
    return round(100 * (plus + minus) / reads, 1), round(100 * plus / (plus + minus), 1)


if __name__ == "__main__":
    verdict, second = follow_up()
    benign, first = first_study()
    print("\nnumbers quoted in the record")
    expect("follow-up verdict", verdict, "undecided")
    expect("first study benign", benign, True)
    for ev, glob, shuf, glob_all, shuf_all, capped, present_none, present_const in (
            ("classical", (0.63, 0.24, 1.01), (-0.16, -0.77, 0.43), 1.44, -1.60, (52.8, 89.0), -8.24, 0.67),
            ("empyrean", (-0.19, -0.67, 0.30), (-0.45, -1.09, 0.20), 0.50, -1.51, (49.2, 78.6), -6.21, 2.58)):
        for control, want in (("global", glob), ("shuffled", shuf)):
            expect(f"{ev} near: present - {control}", tuple(round(x, 2) for x in second[ev, "P", "near", control]), want)
        expect(f"{ev} all reads: present - global", round(second[ev, "P", "all", "global"][0], 2), glob_all)
        expect(f"{ev} all reads: present - shuffled", round(second[ev, "P", "all", "shuffled"][0], 2), shuf_all)
        expect(f"{ev} reads at a limit, share of those at +32", capped_share(ev), capped)
        expect(f"{ev} first study: present - none", round(first[ev, "P", "present", "none"][0], 2), present_none)
        expect(f"{ev} first study: present - const", round(first[ev, "P", "present", "const"][0], 2), present_const)
    print(failures, "failures")
    raise SystemExit(1 if failures else 0)
