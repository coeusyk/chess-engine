"""Recomputes the chosen cell, the held out decision and the detectable difference from the committed tables.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 check.py   run from this folder, standard library only, about 15 seconds
Exits non zero when a recomputed line is not in analysis.txt.
"""
import csv
import statistics
import sys

from analysis import bootstrap_low

EVALS = ("classical", "nnue")


def table(name):
    with open(name) as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def col(rows, name):
    return [float(r[name]) for r in rows]


def choose(name):
    """The fit criterion on one grid table: (margin, cell, rows by cell and evaluator)."""
    cells = {}
    for r in table(name):
        cells.setdefault((float(r["threshold"]), float(r["factor"]), int(r["min_depth"])), {})[r["evaluator"]] = r
    scored = []
    for cell, by_eval in cells.items():
        margin = min(100 * (min(float(r["changed_U"]), float(r["changed_S"])) - float(r["changed_E"]))
                     for r in by_eval.values())
        saving = min(float(r["saving"]) for r in by_eval.values())
        if saving >= 0.05:
            scored.append((margin, cell))
    margin, cell = max(scored, key=lambda x: x[0])  # first cell of the grid order wins a tie
    return margin, cell, cells


def main():
    analysis = open("analysis.txt").read()
    missing = []

    def expect(line):
        print(line)
        if line not in analysis:
            missing.append(line)

    margin, cell, cells = choose("fit-grid.tsv")
    expect(f"== chosen cell T={cell[0]} F={cell[1]} D={cell[2]} (fit margin {margin:+.2f})")

    # Correction after the held out half was seen: the same grid with the stability scale clamp.
    margin2, cell2, clamped = choose("fit-grid-clamped.tsv")
    moved = [(c, ev) for c in cells for ev in EVALS if cells[c][ev] != clamped[c][ev]]
    print(f"clamped grid: chosen cell T={cell2[0]} F={cell2[1]} D={cell2[2]} (fit margin {margin2:+.2f}); "
          f"{len(moved)} rows differ, factors {sorted({c[1] for c, _ in moved})}")
    if cell2[:2] != cell[:2] or any(c[1] != 0.4 for c, _ in moved):
        sys.exit("the clamped grid changes the choice or a row it cannot touch")

    held = table("heldout.tsv")
    diffs = {a: [] for a in ("U", "S", "Ssoft")}
    passes = True
    for ev in EVALS:
        rows = [r for r in held if r["evaluator"] == ev]
        saving = 1 - sum(col(rows, "used_E")) / sum(col(rows, "used_current"))
        rate = {a: 100 * statistics.fmean(col(rows, "changed_" + a)) for a in ("E", "U", "S", "Ssoft", "current")}
        print(f"{ev}: n={len(rows)}, saving {saving:.1%}, changed E {rate['E']:.2f}% U {rate['U']:.2f}% "
              f"S {rate['S']:.2f}% Ssoft {rate['Ssoft']:.2f}% current {rate['current']:.2f}%")
        expect(f"  HELD OUT {ev}: saves {saving:.1%} of current calls; changed vs full budget: E {rate['E']:.2f}%")
        passes &= saving >= 0.05 and rate["E"] < rate["U"] and rate["E"] < rate["S"]
        for arm in diffs:
            diffs[arm].append([float(r["changed_" + arm]) - float(r["changed_E"]) for r in rows])
    for arm, d in diffs.items():
        n = sum(map(len, d))
        pooled = 100 * sum(map(sum, d)) / n
        low = 100 * bootstrap_low(d)
        expect(f"  pooled {arm} - E: {pooled:+.2f} points, one sided 95% lower bound {low:+.2f}")
        if arm != "Ssoft":
            passes &= low > 0
    expect("DECISION: " + ("BUILD" if passes else "DROP"))

    d = diffs["S"]
    n = sum(map(len, d))
    se = 100 * sum(len(x) * statistics.pvariance(x) for x in d) ** 0.5 / n
    differ = sum(v != 0 for x in d for v in x)
    half = sum(abs(v) > 0.5 for x in d for v in x)
    rate_s = 100 * statistics.fmean(col(held, "changed_S"))
    print(f"S - E on {n} held out positions: standard error {se:.2f} points, {differ} positions differ "
          f"({half} by more than one half), S changes {rate_s:.2f}%. Smallest difference that passes the one sided "
          f"95% test: {1.645 * se:.2f} points. True difference found with 80% probability: "
          f"{(1.645 + 0.842) * se:.2f} points.")

    loss = table("static-loss.tsv")
    for ev in EVALS:
        for arm in ("E", "U", "S"):
            x = [float(r["value_ref_cp"]) - float(r["value_move_cp"]) for r in loss
                 if r["evaluator"] == ev and r["arm"] == arm]
            print(f"static loss {ev} {arm}: {len(x)} changed moves, mean {statistics.fmean(x):+.1f} cp, "
                  f"median {statistics.median(x):+.0f} cp")

    if missing:
        sys.exit("NOT IN analysis.txt:\n" + "\n".join(missing))
    print("all recomputed lines are in analysis.txt")


if __name__ == "__main__":
    main()
