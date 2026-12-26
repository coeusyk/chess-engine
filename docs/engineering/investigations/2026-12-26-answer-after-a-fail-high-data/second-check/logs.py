"""Part A of plan.md: counts from the overnight study's traced logs, and the features of each test cut.

Run with python3 -I from this folder:  python3 -I logs.py ../../overnight-20261226/fail-high-answer/data <study data folder>
Writes features.tsv (one row per test cut) and prints the counts."""
import collections
import csv
import glob
import sys

TEST_MAX = 333_333
TB_WIN = 100_000 - 256


def read_logs(folder):
    out = {}
    for ev in ("classical", "nnue"):
        for path in sorted(glob.glob(f"{folder}/{ev}.[0-9]*.out")):
            for line in open(path):
                pid, _, _, records = line.rstrip("\n").split("\t")[:4]
                out[pid] = [r.split(",") for r in records.split(";")]
    return out


def parse(records):
    """depth -> {"passes": [{alpha, beta, start, moves: [(calls, move, score, alpha_at, first, best, exact)]}], "done": ...}"""
    depths = collections.defaultdict(lambda: {"passes": [], "done": None})
    for r in records:
        d = int(r[1])
        if r[0] == "P":
            depths[d]["passes"].append({"start": int(r[2]), "alpha": int(r[3]), "beta": int(r[4]), "moves": [], "running": int(r[3])})
        elif r[0] == "M":
            p = depths[d]["passes"][-1]
            score = int(r[4])
            p["moves"].append((int(r[2]), r[3], score, p["running"], not p["moves"], r[5], r[6] == "1"))
            p["running"] = max(p["running"], score)
        else:
            depths[d]["done"] = (r[3], int(r[4]), int(r[2]))
    return depths


def next_search(passes, k, move):
    for p in passes[k + 1:]:
        for m in p["moves"]:
            if m[1] == move:
                return m
    return None


def classify(again, beta1):
    if again is None:
        return "not searched again"
    _, _, v2, alpha_at, _, _, _ = again
    if v2 >= beta1:
        return "held" if v2 > alpha_at else "undecided"
    return "contradicted"


def a1_all_fail_highs(logs):
    """Every root fail high of every pass that has a later pass at the same depth."""
    counts, done = collections.Counter(), collections.Counter()
    for pid, records in logs.items():
        depths = parse(records)
        for d, info in depths.items():
            passes = info["passes"]
            previous = depths[d - 1]["done"][0] if d - 1 in depths and depths[d - 1]["done"] else None
            for k, p in enumerate(passes[:-1]):
                for _, move, score, _, first, _, _ in p["moves"]:
                    if score < p["beta"]:
                        continue
                    who = "first move" if first else "later move (zero window)"
                    if abs(score) >= TB_WIN:
                        counts[who, "mate or tablebase"] += 1
                        continue
                    counts[who, classify(next_search(passes, k, move), p["beta"])] += 1
                    if not first and info["done"]:
                        best = info["done"][0]
                        done["m" if best == move else "last depth's move" if best == previous else "another"] += 1
    return counts, done


def features(logs, cut):
    """The state at a test cut, from the log."""
    depths = parse(logs[cut["id"]])
    d, budget, m = int(cut["depth"]), int(cut["budget"]), cut["m"]
    info = depths[d]
    passes = [p for p in info["passes"] if p["start"] <= budget]
    previous = depths[d - 1]["done"][0]
    previous_score = depths[d - 1]["done"][1]
    fail_highs, last_k, beta1, alpha1 = 0, None, None, None
    for k, p in enumerate(passes):
        for calls, move, score, _, _, _, _ in p["moves"]:
            if calls <= budget and score >= p["beta"]:
                fail_highs += 1
                if move == m:
                    last_k, beta1, alpha1 = k, p["beta"], p["alpha"]
    failed = passes[last_k]["moves"]
    p_first = next(x for x in failed if x[1] == previous)
    p_state = "failed low" if p_first[2] <= p_first[3] else "exact"
    cut_moves = [x for x in passes[-1]["moves"] if x[0] <= budget] if last_k != len(passes) - 1 else []
    exact_best = cut_moves[-1][5] if cut_moves and cut_moves[-1][6] else None
    exact_score = max(x[2] for x in cut_moves) if exact_best else None
    hole = bool(exact_best and exact_best != m and exact_score >= int(cut["m_score"]))
    # What the uncut search did with this depth afterwards.
    again = next_search(info["passes"], last_k, m)
    final = info["done"][0] if info["done"] else None
    return {
        "evaluator": cut["evaluator"], "id": cut["id"], "budget": budget, "depth": d, "m": m, "today": cut["today"],
        "P": previous, "s_m": int(cut["m_score"]), "beta1": beta1, "alpha1": alpha1, "prev_score": previous_score,
        "margin": int(cut["m_score"]) - beta1, "fail_highs": fail_highs, "p_state": p_state,
        "exact_best": exact_best or "", "exact_score": "" if exact_score is None else exact_score, "hole": int(hole),
        "again": classify(again, beta1),
        "depth_final": "" if final is None else "m" if final == m else "P" if final == previous else "other",
        "ref": cut["ref"],
    }


def main():
    logs, data = read_logs(sys.argv[1]), sys.argv[2]
    print(f"logs: {len(logs)} positions")
    counts, done = a1_all_fail_highs(logs)
    for who in ("first move", "later move (zero window)"):
        total = sum(v for (w, _), v in counts.items() if w == who)
        searched = sum(v for (w, c), v in counts.items() if w == who and c in ("held", "contradicted", "undecided"))
        print(f"A1 {who}: {total} fail highs with a later pass; " + ", ".join(
            f"{c} {counts[who, c]}" for c in ("held", "contradicted", "undecided", "not searched again", "mate or tablebase")))
        if searched:
            print(f"    held among searched again: {counts[who, 'held'] / searched:.1%}")
    print(f"A1 completed depth after a zero window fail high: {dict(done)}")

    cuts = [r for r in csv.DictReader(open(f"{data}/cuts.tsv"), delimiter="\t")
            if r["m"] != r["today"] and int(r["budget"]) <= TEST_MAX]
    rows = [features(logs, c) for c in cuts]
    with open("features.tsv", "w") as out:
        w = csv.DictWriter(out, rows[0].keys(), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    positions = lambda rs: len({r["id"] for r in rs})
    print(f"test cuts {len(rows)} in {positions(rows)} positions")
    for ev in ("classical", "nnue", None):
        rs = [r for r in rows if ev in (None, r["evaluator"])]
        print(f"  {ev or 'pooled'}: m searched again later: {dict(collections.Counter(r['again'] for r in rs))}")
        print(f"  {ev or 'pooled'}: completed depth chose: {dict(collections.Counter(r['depth_final'] or 'not completed' for r in rs))}")
    hole = [r for r in rows if r["hole"]]
    print(f"A2 exact score of another move at least s_m in the cut pass: {len(hole)} cuts in {positions(hole)} positions;"
          f" that move is P in {sum(r['exact_best'] == r['P'] for r in hole)}, a third move in {sum(r['exact_best'] != r['P'] for r in hole)}")
    print(f"    exact score of another move in the cut pass at all: {sum(r['exact_best'] not in ('', r['m']) for r in rows)} cuts")
    print(f"    study reference agrees there with m {sum(r['m'] == r['ref'] for r in hole)}, with today "
          f"{sum(r['today'] == r['ref'] for r in hole)}; completed depth chose {dict(collections.Counter(r['depth_final'] for r in hole))}")
    print(f"A3 P in the pass where m failed high: {dict(collections.Counter(r['p_state'] for r in rows))}")


if __name__ == "__main__":
    main()
