"""Replay of saved move choices: Vex against a 400-evaluation network search, and what a selector could add.

Usage: python analyse.py roots.tsv      (standard library only, about ten seconds)

It reads saved moves and saved grades. It runs no engine and no network.

Arms: B256 and B1M are Vex 0.9.0 with Empyrean I at 256,000 and 1,000,000 visits. N100 and N400 are the
small Leela network's own search. D100 and D400 are Vex at 256,000 visits with root prices from the visit
shares of N100 and N400 (the "hybrid"). Grades are for the position after the move, from the opponent's side:
sf19 is Stockfish 19 at depth 16, sf12 is Stockfish 12 at 1,000,000 nodes.
Values are win probabilities, 1 / (1 + 10^(-cp / 400)), with 3200 cp for a mate. Equal moves count as 0.
"""
import csv
import random
import sys

GRADERS = ("sf19", "sf12")


def value(grade: str) -> float:
    kind, number = grade.split(":")
    cp = int(number)
    if kind == "mate":
        cp = 3200 if cp > 0 else -3200
    return 1 - 1 / (1 + 10 ** (-max(-3200, min(3200, cp)) / 400))


def difference(row: dict, a: str, b: str, grader: str) -> float:
    """Value of the move of arm a minus the value of the move of arm b."""
    if row[a + "_move"] == row[b + "_move"]:
        return 0.0
    return value(row[f"{a}_{grader}"]) - value(row[f"{b}_{grader}"])


def interval(values: list, rng: random.Random, rounds: int = 4000) -> str:
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(rounds))
    low, high = means[int(0.025 * rounds)], means[int(0.975 * rounds)]
    return f"{sum(values) / n:+.4f} [{low:+.4f}, {high:+.4f}]"


def main(path: str) -> None:
    rows = list(csv.DictReader(open(path), delimiter="\t"))
    rng = random.Random(20261225)
    print("positions", len(rows))

    print("\nStrong preferences, both graders above 0.05, and the ones the hybrid keeps (same move)")
    for vex in ("B256", "B1M"):
        ours = [r for r in rows if all(difference(r, vex, "N400", g) > 0.05 for g in GRADERS)]
        theirs = [r for r in rows if all(difference(r, "N400", vex, g) > 0.05 for g in GRADERS)]
        kept = sum(r["D400_move"] == r[vex + "_move"] for r in ours)
        kept_net = sum(r["D400_move"] == r["N400_move"] for r in theirs)
        print(f"  {vex}: for Vex {len(ours)}, for the network {len(theirs)}; "
              f"D400 keeps {kept} and {kept_net}")

    def report(name: str, pick) -> None:
        arms = [pick(r) for r in rows]
        changed = sum(r[a + "_move"] != r["N400_move"] for r, a in zip(rows, arms))
        cells = " | ".join(f"{g} {interval([difference(r, a, 'N400', g) for r, a in zip(rows, arms)], rng)}"
                           for g in GRADERS)
        print(f"  {name:<62} changed {changed:3d} | {cells}")

    print("\nGain over the network search alone. One grader selects, so only the OTHER grader's column counts")
    for vex in ("B256", "B1M"):
        for selector in GRADERS:
            report(f"near-perfect selector ({selector}) between N400 and {vex}",
                   lambda r: vex if difference(r, vex, "N400", selector) > 0.02 else "N400")

    print("\nSelectors that need no grader")
    stable = lambda r: r["B1M_move"] == r["B256_move"]
    settled = lambda r: r["N100_move"] == r["N400_move"]
    report("Vex's move whenever 1M visits confirm 256k", lambda r: "B1M" if stable(r) else "N400")
    report("Vex's 1M move whenever the network changed its mind", lambda r: "N400" if settled(r) else "B1M")
    report("both conditions together", lambda r: "B1M" if stable(r) and not settled(r) else "N400")
    report("the hybrid D400", lambda r: "D400")
    report("Vex at 1M visits alone", lambda r: "B1M")


if __name__ == "__main__":
    main(sys.argv[1])
