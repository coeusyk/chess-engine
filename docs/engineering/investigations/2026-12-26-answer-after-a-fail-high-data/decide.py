"""Recomputes the counts and the decision of the fail high study from cuts.tsv, positions.tsv and loss.tsv.

Usage: python3 decide.py   run from the folder with the tables, standard library only
"""
import csv
import math
import statistics

EVALS = ("classical", "nnue")
TEST_MAX = 333_333
MATCH_MOVES = {"classical": (119_340, 1000), "nnue": (243_070, 1956)}  # searched moves and games (time study, q1)


def table(name):
    with open(name) as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def sign_p(wins, losses):
    n = wins + losses
    return sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n if n else 1.0


def compare(rows, values):
    """Position level counts and mean paired loss (m minus today) over cuts where the two moves differ."""
    by_position = {}
    for r in rows:
        by_position.setdefault((r["evaluator"], r["id"]), []).append(r)
    result = {ev: [0, 0, 0] for ev in EVALS}  # positions for m, for today, tied
    loss = {ev: [] for ev in EVALS}
    for (ev, pid), cuts in by_position.items():
        for_m = sum(r["m"] == r["ref"] and r["today"] != r["ref"] for r in cuts)
        for_today = sum(r["today"] == r["ref"] and r["m"] != r["ref"] for r in cuts)
        result[ev][0 if for_m > for_today else 1 if for_today > for_m else 2] += 1
        if values:
            loss[ev].append(statistics.fmean(values[pid, r["today"]] - values[pid, r["m"]] for r in cuts))
    return result, loss


def main():
    cuts, positions = table("cuts.tsv"), table("positions.tsv")
    values = {(r["id"], r["move"]): int(r["value_cp"]) for r in table("loss.tsv")}
    differ = [r for r in cuts if r["m"] != r["today"]]
    test = [r for r in differ if int(r["budget"]) <= TEST_MAX]
    print(f"cuts in the case {len(cuts)}, moves differ {len(differ)}, at or below {TEST_MAX} calls {len(test)}, "
          f"of those with an exact third move today {sum(int(r['third']) for r in test)}")

    result, loss = compare(test, values)
    wins, losses, ties = (sum(result[ev][i] for ev in EVALS) for i in range(3))
    for ev in EVALS:
        print(f"{ev}: positions for m {result[ev][0]}, for today's move {result[ev][1]}, tied {result[ev][2]}, "
              f"mean loss m minus today {statistics.fmean(loss[ev]):+.2f} cp")
    pooled_loss = statistics.fmean(loss["classical"] + loss["nnue"])
    p = sign_p(wins, losses)
    print(f"pooled: {wins} for m, {losses} for today, {ties} tied, one sided sign test p = {p:.4g}, "
          f"mean loss m minus today {pooled_loss:+.2f} cp")

    cut_rows = [r for r in test]
    print(f"reference against cut: mean depth of the cut iteration "
          f"{statistics.fmean(int(r['depth']) for r in cut_rows):.1f}, of the reference "
          f"{statistics.fmean(int(r['ref_depth']) for r in cut_rows):.1f}; budget ratio at least "
          f"{1_000_000 / max(int(r['budget']) for r in cut_rows):.1f}")
    for sample in ("A", "B"):
        r, _ = compare([x for x in test if x["sample"] == sample], None)
        w, l = (sum(r[ev][i] for ev in EVALS) for i in (0, 1))
        print(f"sample {sample} alone: {w} for m, {l} for today, p = {sign_p(w, l):.4g}")
    all_cuts = [x for x in test]
    agree_m = statistics.fmean(x["m"] == x["ref"] for x in all_cuts)
    agree_t = statistics.fmean(x["today"] == x["ref"] for x in all_cuts)
    print(f"per cut (not independent): m is the reference move in {agree_m:.1%}, today's move in {agree_t:.1%}")

    total = sum(int(r["game_moves"]) for r in positions)
    frequency = sum(int(r["game_moves"]) * int(r["own_case_differs"]) for r in positions) / total
    moves = sum(MATCH_MOVES[ev][0] for ev in EVALS)
    per_engine_game = moves / sum(MATCH_MOVES[ev][1] for ev in EVALS) / 2
    own = sum(int(r["own_case_differs"]) for r in positions)
    print(f"own clock: {sum(int(r['own_cut']) for r in positions)} of {len(positions)} positions cut by the hard "
          f"limit, {sum(int(r['censored']) for r in positions)} beyond the logs, {own} in the case with another move")
    print(f"frequency, weighted by game length: {100 * frequency:.2f} per 100 moves, "
          f"{frequency * per_engine_game:.2f} per engine and game")
    for ev, real in (("classical", 22.2), ("nnue", 27.3)):
        rows = [r for r in positions if r["evaluator"] == ev]
        sim = 100 * statistics.fmean(int(r["own_cut"]) for r in rows)
        f = sum(int(r["game_moves"]) * int(r["own_case_differs"]) for r in rows) / sum(int(r["game_moves"]) for r in rows)
        print(f"  {ev}: {100 * f:.2f} per 100 moves; hard limit reached {sim:.1f}% simulated, {real}% in the match, "
              f"scaled {100 * f * real / sim:.2f} (reported only)")

    conditions = {
        "sign test p below 0.05": p < 0.05,
        "more positions for m with each evaluator": all(result[ev][0] > result[ev][1] for ev in EVALS),
        "mean loss not worse": pooled_loss <= 0,
        "frequency at least 0.3 per 100 moves": frequency >= 0.003,
    }
    for name, ok in conditions.items():
        print(f"  {'holds ' if ok else 'FAILS '} {name}")
    print("DECISION:", "BUILD" if all(conditions.values()) else "DROP")


if __name__ == "__main__":
    main()
