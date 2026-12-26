"""Fail high study: tables from the new logs (plan.md). Run from the evidence folder.

Usage: python3 failhigh.py <time-by-effort folder> cuts    validity against the old logs, cuts.tsv, positions.tsv,
                                                           check.<evaluator>.in (engine check) and child.<evaluator>.in
       python3 failhigh.py <time-by-effort folder> verify  engine check results and loss.tsv from the searches
"""
import glob
import random
import sys

sys.dont_write_bytecode = True
EVALS = ("classical", "nnue")
K = {"classical": 4174, "nnue": 2961}
FIXED = (10_000, 15_000, 22_000, 33_000, 50_000, 75_000, 110_000, 160_000, 240_000, 330_000)
TEST_MAX = 333_333
TB_WIN = 100_000 - 256  # Searcher.TB_WIN_SCORE: mate and tablebase scores
CUT_COLUMNS = "evaluator id sample budget depth ref_depth alpha beta m_score m today ref third".split()


def read_log(path_glob):
    out = {}
    for path in sorted(glob.glob(path_glob)):
        for line in open(path):
            pid, final, _, records = line.rstrip("\n").split("\t")[:4]
            out[pid] = (final, [r.split(",") for r in records.split(";")])
    return out


def replay(records, cut):
    """State of the search cut at `cut` calls, or None when it had already finished its last iteration."""
    done = [r for r in records if r[0] == "D" and int(r[2]) <= cut]
    depth = int(done[-1][1]) + 1 if done else 1
    previous = done[-1][3] if done else None
    passes, m, m_score, m_pass = 0, None, 0, 0
    alpha = beta = 0
    best, exact = None, False
    for r in records:
        if r[0] == "D" or int(r[1]) != depth or int(r[2]) > cut:
            continue
        if r[0] == "P":
            passes, alpha, beta, best, exact = passes + 1, int(r[3]), int(r[4]), None, False
            continue
        move, score = r[3], int(r[4])
        if m == move and passes != m_pass:
            m = None
        if score >= beta:
            m, m_score, m_pass = move, score, passes
        best, exact = r[5], r[6] == "1"
    if not passes:
        return None
    today = best if exact else previous if previous else best
    third = bool(exact and m and best not in (m, previous))
    return {"depth": depth, "alpha": alpha, "beta": beta, "m": m, "m_score": m_score, "today": today, "third": third}


def check_pass_log(records):
    """A fail high must be the last move of its pass."""
    bad, high = 0, False
    beta = 0
    for r in records:
        if r[0] == "P":
            high, beta = False, int(r[4])
        elif r[0] == "M":
            bad += high
            high = int(r[4]) >= beta
    return bad


def cuts(old):
    sys.path.insert(0, old)
    import analysis  # the simulator of the time study, unchanged

    weights = {}
    for ev in EVALS:
        for line in open(f"{old}/data/{ev}.ply.tsv"):
            f = line.rstrip("\n").split("\t")
            if f[0] == "PLY" and f[16] and f[15] and int(f[15]) < 40 and float(f[16]) > 0:
                weights[ev, f[1]] = weights.get((ev, f[1]), 0) + 1

    cut_rows, pos_rows, invalid = [], [], []
    for ev in EVALS:
        meta = {line.split("\t")[0]: line.rstrip("\n").split("\t") for line in open(f"{old}/data/{ev}.meta.tsv")}
        new = read_log(f"data/{ev}.[0-9]*.out")
        previous_logs = {}
        for path in glob.glob(f"{old}/data/{ev}.[0-9]*.out"):
            for line in open(path):
                f = line.rstrip("\n").split("\t")
                previous_logs[f[0]] = (f[1], [tuple(r.split(",")[:4]) for r in f[3].split(";")])
        if set(new) != set(previous_logs):
            invalid.append(f"{ev}: {len(new)} new and {len(previous_logs)} old positions")
        for pid, (final, records) in new.items():
            done = [(r[1], r[2], r[3], r[4]) for r in records if r[0] == "D"]
            if (final, done) != previous_logs.get(pid):
                invalid.append(f"{pid}: differs from the old log")
            if check_pass_log(records):
                invalid.append(f"{pid}: fail high is not the last move of its pass")

        old_positions = analysis.load(f"{old}/data", ev)
        for p in old_positions:
            _, records = new[p.id]
            ref_depth = max(int(r[1]) for r in records if r[0] == "D")
            weight = weights[ev, meta[p.id][1]]
            hard = p.hard_ms * K[ev]
            move, used, _, censored = analysis.sim(p, K[ev])
            own = not censored and used >= hard and hard <= 1_000_000
            state = replay(records, int(hard)) if own else None
            if own and (state is None or state["today"] != move):
                invalid.append(f"{p.id}: replay of the own clock cut differs from the simulator")
            pos_rows.append((ev, p.id, weight, int(hard), int(own), int(censored),
                             int(bool(state and state["m"] and abs(state["m_score"]) < TB_WIN
                                      and state["m"] != state["today"]))))
            budgets = [("B", b) for b in FIXED] + ([("A", int(hard))] if own else [])
            for sample, budget in budgets:
                s = replay(records, budget)
                if s and s["m"] and abs(s["m_score"]) < TB_WIN:
                    cut_rows.append((ev, p.id, sample, budget, s["depth"], ref_depth, s["alpha"], s["beta"],
                                     s["m_score"], s["m"], s["today"], p.final, int(s["third"])))

    with open("cuts.tsv", "w") as out:
        out.write("\t".join(CUT_COLUMNS) + "\n")
        out.writelines("\t".join(map(str, r)) + "\n" for r in cut_rows)
    with open("positions.tsv", "w") as out:
        out.write("evaluator\tid\tgame_moves\thard_calls\town_cut\tcensored\town_case_differs\n")
        out.writelines("\t".join(map(str, r)) + "\n" for r in pos_rows)

    rng = random.Random(20261226)
    for ev in EVALS:
        fens = dict(line.rstrip("\n").split("\t") for line in open(f"{old}/data/{ev}.pos.tsv"))
        case = sorted({(r[1], r[3], r[10]) for r in cut_rows if r[0] == ev})
        with open(f"data/check.{ev}.in", "w") as out:
            for pid, budget, today in rng.sample(case, min(200, len(case))):
                out.write(f"{pid}\t{fens[pid]}\t#{budget}\n")
        children = set()
        for r in cut_rows:
            if r[0] == ev and r[9] != r[10] and r[3] <= TEST_MAX:
                children |= {(r[1], r[9]), (r[1], r[10]), (r[1], r[11])}
        with open(f"data/child.{ev}.in", "w") as out:
            out.writelines(f"{pid}\t{fens[pid]}\t{move}\n" for pid, move in sorted(children))
        print(f"{ev}: {len(case)} distinct cuts in the case, {len(children)} child searches")
    print(f"invalid findings: {len(invalid)}")
    for line in invalid[:10]:
        print("  ", line)


def verify():
    with open("cuts.tsv") as f:
        rows = [line.rstrip("\n").split("\t") for line in f][1:]
    today = {(r[1], r[3]): r[10] for r in rows}
    for ev in EVALS:
        n = wrong = 0
        for line in open(f"data/check.{ev}.out"):
            pid, budget, move = line.rstrip("\n").split("\t")[:3]
            n += 1
            wrong += today[pid, budget[1:]] != move
        print(f"engine check {ev}: {n} cuts of the case, {wrong} moves differ")
    value = {}
    for ev in EVALS:
        for line in open(f"data/child.{ev}.out"):
            key, _, score = line.rstrip("\n").split("\t")[:3]
            value[tuple(key.split(":"))] = max(-1000, min(1000, -int(score)))
    with open("loss.tsv", "w") as out:
        out.write("id\tmove\tvalue_cp\n")
        out.writelines(f"{pid}\t{move}\t{v}\n" for (pid, move), v in sorted(value.items()))


if __name__ == "__main__":
    if sys.argv[2] == "cuts":
        cuts(sys.argv[1])
    else:
        verify()
