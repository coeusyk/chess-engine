"""Replay of the built rule against the cuts of the study. Run from the study folder (fail-high-answer):
python3 ../fail-high-build/replay.py prepare   writes ../fail-high-build/replay/cuts.in and sample.tsv
python3 ../fail-high-build/replay.py compare   reads out-{develop,on,off}.tsv and prints the reading

The cuts are the study's test cuts (moves differ, at most 333,333 calls; 658 rows of cuts.tsv). The others are a sample
of 1,200 cuts, seed 20261226: 600 per evaluator, drawn from every logged position at the study's fixed budgets, without
the test cuts."""
import collections
import csv
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, ".")
import failhigh as study

OLD = "../time-by-effort"
OUT = "../fail-high-build/replay"
SEED, PER_EVALUATOR = 20261226, 600


def test_cuts():
    return [r for r in csv.DictReader(open("cuts.tsv"), delimiter="\t")
            if r["m"] != r["today"] and int(r["budget"]) <= study.TEST_MAX]


def prepare():
    fens = {ev: dict(line.rstrip("\n").split("\t") for line in open(f"{OLD}/data/{ev}.pos.tsv")) for ev in study.EVALS}
    cuts = {(r["evaluator"], r["id"], int(r["budget"])) for r in test_cuts()}
    sample = set()
    rng = random.Random(SEED)
    for ev in study.EVALS:
        others = [(ev, pid, b) for pid in sorted(fens[ev]) for b in study.FIXED if (ev, pid, b) not in cuts]
        sample |= set(rng.sample(others, PER_EVALUATOR))
    with open(f"{OUT}/cuts.in", "w") as out:
        out.writelines(f"{ev}\t{pid}\t{b}\t{fens[ev][pid]}\n" for ev, pid, b in sorted(cuts | sample))
    with open(f"{OUT}/sample.tsv", "w") as out:
        out.writelines(f"{ev}\t{pid}\t{b}\n" for ev, pid, b in sorted(sample))
    print(f"test cuts: {len(test_cuts())} rows, {len(cuts)} distinct searches; other cuts: {len(sample)}")


def outputs(name):
    rows = [line.rstrip("\n").split("\t") for line in open(f"{OUT}/out-{name}.tsv")]
    return {(r[0], r[1], int(r[2])): {"move": r[3], "score": int(r[4]), "bound": r[5], "depth": r[6], "report": r[7],
                                      "nodes": r[8]} for r in rows}


def compare():
    develop, on, off = outputs("develop"), outputs("on"), outputs("off")
    if not set(develop) == set(on) == set(off):
        raise SystemExit("the three runs did not search the same cuts")
    fens = {(f[0], f[1], int(f[2])): f[3] for f in (line.rstrip("\n").split("\t") for line in open(f"{OUT}/cuts.in"))}
    expected = {(r["evaluator"], r["id"], int(r["budget"])): r["m"] for r in test_cuts()}
    with open(f"{OUT}/replay.tsv", "w") as out:
        out.write("evaluator\tid\tbudget\tfail_high_move\tdevelop\ton\toff\ton_bound\tdevelop_cp\ton_cp\tfen\n")
        for k in sorted(develop):
            out.write("\t".join(map(str, (*k, expected.get(k, ""), develop[k]["move"], on[k]["move"], off[k]["move"],
                                          on[k]["bound"], develop[k]["score"], on[k]["score"], fens[k]))) + "\n")
    rows = test_cuts()
    key = lambda r: (r["evaluator"], r["id"], int(r["budget"]))
    for label, wrong in (
            ("key on plays the failing move m", [r for r in rows if on[key(r)]["move"] != r["m"]]),
            ("key on marks the line a lower bound", [r for r in rows if on[key(r)]["bound"] != "1"]),
            ("key on reports the score of the fail high", [r for r in rows if on[key(r)]["score"] != int(r["m_score"])]),
            ("develop plays the study's move of today", [r for r in rows if develop[key(r)]["move"] != r["today"]]),
            ("key off plays what develop plays", [r for r in rows if off[key(r)]["move"] != develop[key(r)]["move"]])):
        ev = collections.Counter(r["evaluator"] for r in rows)
        bad = collections.Counter(r["evaluator"] for r in wrong)
        print(f"test cuts, {label}: " + ", ".join(f"{e} {ev[e] - bad[e]}/{ev[e]}" for e in study.EVALS)
              + f", all {len(rows) - len(wrong)}/{len(rows)}")
    sample = [(ev, pid, int(b)) for ev, pid, b in
              (line.rstrip("\n").split("\t") for line in open(f"{OUT}/sample.tsv"))]
    fields = ("move", "score", "depth", "nodes")
    for name, side in (("on", on), ("off", off)):
        for ev in study.EVALS:
            mine = [k for k in sample if k[0] == ev]
            moves = [k for k in mine if side[k]["move"] != develop[k]["move"]]
            any_field = [k for k in mine if any(side[k][f] != develop[k][f] for f in fields)]
            print(f"other cuts, key {name}, {ev}: same move as develop {len(mine) - len(moves)}/{len(mine)}; "
                  f"move, score, depth and nodes all equal in {len(mine) - len(any_field)}; marked a bound "
                  f"{sum(side[k]['bound'] == '1' for k in mine)}")
    everything = list(develop)
    for name, side in (("develop", develop), ("on", on), ("off", off)):
        print(f"{name}: {len(everything)} searches, reported line wrong in "
              f"{collections.Counter(side[k]['report'] for k in everything if side[k]['report'] != 'ok') or 0}")
    first = outputs("on-v1")  # the build before the narrowing: the played move must be the same everywhere
    print(f"candidate plays the move of its first form in {sum(on[k]['move'] == first[k]['move'] for k in everything)}"
          f"/{len(everything)}")
    changed = [k for k in sample if any(on[k][f] != develop[k][f] for f in fields)]
    gap = sorted(on[k]["score"] - develop[k]["score"] for k in changed)
    if changed:
        print(f"other cuts, key on, where a field differs: {len(changed)}, fields "
              f"{sorted({f for k in changed for f in fields if on[k][f] != develop[k][f]})}, all marked a bound "
              f"{all(on[k]['bound'] == '1' for k in changed)}, bound minus develop's score {gap[0]} to {gap[-1]} cp, "
              f"median {gap[len(gap) // 2]}")


if __name__ == "__main__":
    prepare() if sys.argv[1] == "prepare" else compare()
