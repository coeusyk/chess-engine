"""Recompute the principal numbers of the review from the committed files and fail if one differs.

Usage: python reproduce.py      (standard library only, a few seconds, run from any folder)

It replays saved outputs. It runs no engine, no network and no grader, so it confirms the arithmetic and the
selection of rows and says nothing about whether the original runs would come out the same again.
The legal-move check of the mate claims is mated-scores/verify_claims.py, which needs python-chess.
"""
import csv
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATED = -(100_000 - 128)  # MATE_SCORE and MAX_PLY of Searcher.java


def table(name: str) -> list:
    with open(HERE / name, newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def check(label: str, found, expected) -> None:
    ok = abs(found - expected) < 1e-9 if isinstance(expected, float) else found == expected
    print(f"{'ok  ' if ok else 'FAIL'} {label}: {found}")
    if not ok:
        raise SystemExit(f"expected {expected}")


def sign_test(a: int, b: int) -> float:
    n, k = a + b, min(a, b)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def mated_scores() -> None:
    print("\nSection 1, mated scores")
    verdict = {(r["fen"], -int(r["claimed_score_in_moves"])): r["verdict"]
               for r in table("mated-scores/original-verdicts.tsv")}
    events = [line.split("\t") for line in (HERE / "mated-scores/events.tsv").read_text().splitlines()]
    windows, claims = Counter(), set()
    for fen, ply, _, score, alpha, futility, capture in events:
        claim = (fen, (100_000 + int(score) - int(ply)) // 2)
        claims.add(claim)
        rule = "+".join(n for n, k in (("futility", futility), ("capture", capture)) if int(k))
        windows[rule, "mated alpha" if int(alpha) <= MATED else "ordinary", verdict[claim]] += 1
    check("rows and distinct claims", (len(events), len(claims)), (89, 70))
    check("claims refuted by the original solver", Counter(verdict.values())["FALSE"], 49)
    check("rows by rule, window and verdict", dict(sorted(windows.items())), {
        ("capture", "mated alpha", "FALSE"): 13, ("capture", "mated alpha", "TRUE"): 17,
        ("futility", "ordinary", "FALSE"): 27, ("futility", "ordinary", "TRUE"): 7,
        ("futility+capture", "ordinary", "FALSE"): 25})
    second = [r for r in table("mated-scores/verified.tsv") if r["verdict"] != "UNCHECKED"]
    agree = sum(verdict[r["fen"], int(r["mated_in"])] == r["verdict"] for r in second)
    check("claims rechecked and in agreement", (len(second), agree), (58, 58))
    rows = table("mated-scores/repair-comparison.tsv")
    solved = lambda cell: cell.startswith("mate:") and int(cell[5:]) > 0
    for arm, nodes, expected in (("conservative", "200000", (259, 259, 1, 1)),
                                 ("return_alpha", "200000", (259, 259, 0, 0)),
                                 ("conservative", "1000000", (319, 316, 5, 2))):
        a = [solved(r[f"reference_{nodes}"]) for r in rows]
        b = [solved(r[f"{arm}_{nodes}"]) for r in rows]
        check(f"mates of {len(rows)}, {arm} at {nodes}: reference, repair, lost, gained",
              (sum(a), sum(b), sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))),
              expected)


def correction_history() -> None:
    print("\nSection 2, correction history")
    text = (HERE / "correction-history/classical-depth13.txt").read_text()
    number = lambda name: int(re.search(rf"\b{name}=(\d+)", text).group(1))
    check("reads", number("lookups"), 11_856_004)
    check("share of reads at the cap", round(number("saturated") / number("lookups"), 3), 0.657)
    check("saturated entries per search at the end", round(number("endSaturated") / 31), 1989)
    counters = (HERE / "mated-scores/run-counters.txt").read_text()
    check("logged nodes per search in the run of section 1",
          round(int(re.search(r"events=(\d+)", counters).group(1)) / 298, 2), 0.3)


def late_quiets() -> None:
    print("\nSection 3, late quiet moves")
    time, nodes = defaultdict(dict), {}
    for r in table("late-quiet-pruning/timing.tsv"):
        time[r["evaluator"], r["pair"]][r["build"]] = int(r["search_ns"])
        nodes[r["evaluator"], r["build"]] = int(r["main_nodes"]) + int(r["quiescence_nodes"])
    for evaluator, median, ratio in (("classical", 0.90, 1.026), ("nnue", 0.864, 1.032)):
        ratios = [v["pre"] / v["ref"] for k, v in time.items() if k[0] == evaluator]
        check(f"median time ratio of {len(ratios)} pairs, {evaluator}", round(statistics.median(ratios), 3), median)
        check(f"main and quiescence nodes, {evaluator}",
              round(nodes[evaluator, "pre"] / nodes[evaluator, "ref"], 3), ratio)
    calls = {(r["evaluator"], r["build"]): int(r["main_entries"]) + int(r["quiescence_nodes"])
             for r in table("late-quiet-pruning/bench-calls.tsv")}
    for evaluator, ratio in (("classical", 0.847), ("nnue", 0.855)):
        check(f"search calls on the bench, {evaluator}",
              round(calls[evaluator, "pre"] / calls[evaluator, "ref"], 3), ratio)
    rows = [r for r in table("late-quiet-pruning/screen-outcomes.tsv") if r["mate_in"]]
    solved = lambda cell: cell.startswith("mate:") and int(cell[5:]) > 0
    for name, expected in (("classical", (1050, 730, 729, 10, 9, 2)), ("empyrean", (1050, 771, 771, 11, 11, 0))):
        a = [solved(r[name + "_reference"]) for r in rows]
        b = [solved(r[name + "_rule"]) for r in rows]
        lost = [r for r, x, y in zip(rows, a, b) if x and not y]
        check(f"known mates, reference, rule, lost, gained, lost in 3 or less, {name}",
              (len(rows), sum(a), sum(b), len(lost), sum(y and not x for x, y in zip(a, b)),
               sum(int(r["mate_in"]) <= 3 for r in lost)), expected)


def fifty_move() -> None:
    print("\nSection 4, fifty-move rule")
    line = next(x for x in (HERE / "fifty-move/fixed-depth-11.txt").read_text().splitlines() if x.startswith("KQvKR"))
    at0, at75 = map(int, re.findall(r"nodes=(\d+)", line)[:2])
    check("queen against rook, clock 75 over clock 0", round(at75 / at0, 1), 15.9)
    work = defaultdict(dict)
    for r in table("fifty-move/table-policies.tsv"):
        work[r["position"], r["depth"]][r["policy"]] = int(r["entries"])
    deep = [v for k, v in work.items() if k[1] == "13"]
    for policy, expected in (("move_only", 0.85), ("clock_bucket", 0.47)):
        mean = math.exp(sum(math.log(v[policy] / v["develop"]) for v in deep) / len(deep))
        check(f"geometric mean over {len(deep)} positions at depth 13, {policy}", round(mean, 2), expected)


def move_quality() -> None:
    print("\nSection 7, move quality as a screen")
    changes = {r["code"]: r for r in table("move-quality-screen/changes.tsv")}
    sums = {code: [0.0] * 1500 for code in changes}
    for r in table("move-quality-screen/graded-differences.tsv"):
        sums[r["code"]][int(r["position"])] += float(r["difference"]) / 2
    z = {code: statistics.fmean(d) / (statistics.stdev(d) / math.sqrt(1500)) for code, d in sums.items()}
    historical = sorted((c for c, r in changes.items() if r["group"] == "historical"), key=z.get)
    check("historical changes", len(historical), 15)
    check("last place, match Elo and z", (changes[historical[0]]["change"], changes[historical[0]]["match_elo"],
                                          round(z[historical[0]], 2)), ("H1 RFP", "51.5", -3.04))


if __name__ == "__main__":
    mated_scores()
    correction_history()
    late_quiets()
    fifty_move()
    move_quality()
    print("\nSection 6 is replayed by disagreement/analyse.py")
