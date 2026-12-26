"""Replay of the narrowed rule on develop ae50e6bc, against the cuts of the study (PR #591). Run from the data folder.

python3 -I merged/replay_merged.py prepare OUT          writes OUT/cuts.in from replay.tsv, the input of ../Replay.java
python3 -I merged/replay_merged.py table OUT            reads OUT/out-{develop,on,off,unnarrowed}.tsv written by
                                                        Replay.java and writes merged/replay-merged.tsv
python3 -I merged/replay_merged.py compare              judges merged/replay-merged.tsv

develop is ae50e6bc, on and off are the candidate 89de1595 with and without -Dvex.failhighanswer=off, unnarrowed is the
merge 244c1378, which has no rule for a higher score of the cut pass. The criteria, fixed before the runs: (1) key off
gives develop's move, score, depth and nodes on every cut; (2) wherever key on differs from develop in any of those, the
line is marked a bound and the played move is another than develop's; (3) on the 1,200 cuts outside the study's test set
key on equals develop in all four; (4) the two cuts with an exact score above the bound (nnue-1529 and nnue-1845 at
110,000) give develop's answer; (5) every reported line starts with the answer and is legal. The number of test cuts that
play the study's move is reported and is not a criterion, since develop now has #584. The unnarrowed build was added after
the first reading, to tell the narrowing from the tree change."""
import csv
import sys

NARROWED = {("nnue", "nnue-1529", "110000"), ("nnue", "nnue-1845", "110000")}
BUILDS = ("develop", "on", "off", "unnarrowed")
COLUMNS = ("move", "score", "bound", "depth", "report", "nodes")  # in the order of Replay.java
FIELDS = ("move", "score", "depth", "nodes")
TABLE = "merged/replay-merged.tsv"


def committed():
    return {(r["evaluator"], r["id"], r["budget"]): r for r in csv.DictReader(open("replay.tsv"), delimiter="\t")}


def prepare(folder):
    old = committed()
    with open(f"{folder}/cuts.in", "w") as out:
        out.writelines("\t".join((*k, r["fen"])) + "\n" for k, r in old.items())
    print(f"{len(old)} cuts, of them {sum(bool(r['fail_high_move']) for r in old.values())} test cuts")


def table(folder):
    runs = {}
    for name in BUILDS:
        rows = [line.rstrip("\n").split("\t") for line in open(f"{folder}/out-{name}.tsv")]
        runs[name] = {tuple(r[:3]): r[3:] for r in rows}
    keys = sorted(runs["develop"])
    assert all(sorted(run) == keys for run in runs.values()), "the runs did not search the same cuts"
    with open(TABLE, "w") as out:
        out.write("\t".join(["evaluator", "id", "budget"] + [f"{b}_{c}" for b in BUILDS for c in COLUMNS]) + "\n")
        out.writelines("\t".join([*k] + [v for b in BUILDS for v in runs[b][k]]) + "\n" for k in keys)
    print(f"{len(keys)} rows written to {TABLE}")


def compare():
    old = committed()
    rows = {(r["evaluator"], r["id"], r["budget"]): r for r in csv.DictReader(open(TABLE), delimiter="\t")}
    assert set(rows) == set(old), "the table does not hold the cuts of replay.tsv"
    same = lambda k, a, b: all(rows[k][f"{a}_{f}"] == rows[k][f"{b}_{f}"] for f in FIELDS)
    test = [k for k in old if old[k]["fail_high_move"]]
    others = [k for k in old if not old[k]["fail_high_move"]]
    off_bad = [k for k in old if not same(k, "off", "develop")]
    differ = {k for k in old if not same(k, "on", "develop")}
    unmarked = [k for k in differ if rows[k]["on_bound"] != "1" or rows[k]["on_move"] == rows[k]["develop_move"]]
    wrong = [(b, k) for b in BUILDS for k in old if rows[k][f"{b}_report"] != "ok"]
    print(f"searches per build: {len(old)}; test cuts {len(test)}, others {len(others)}")
    print(f"1 key off differs from develop: {len(off_bad)}")
    print(f"2 key on differs from develop: {len(differ)}; of those not marked a bound or with the same move: {len(unmarked)}")
    print(f"3 other cuts where key on differs from develop: {sum(k in differ for k in others)} of {len(others)}")
    print(f"4 narrowed cuts that differ from develop: {len(NARROWED & differ)} of {len(NARROWED)}")
    print(f"5 reported lines that are wrong: {len(wrong)}")
    narrowing = sorted(k for k in old if not same(k, "on", "unnarrowed"))
    print(f"searches the narrowing changes (on against unnarrowed): {len(narrowing)}")
    for k in narrowing:
        r = rows[k]
        print(f"    {k[1]} {k[2]}: {r['unnarrowed_move']} {r['unnarrowed_score']} before, {r['on_move']} {r['on_score']} now")
    plays = {k for k in test if rows[k]["on_move"] == old[k]["fail_high_move"] and rows[k]["on_bound"] == "1"}
    print(f"test cuts that play the study's failing move as a bound: {len(plays)} of {len(test)}")
    for k in sorted(set(test) - plays):
        r = rows[k]
        print(f"    not played: {k[1]} {k[2]}: m {old[k]['fail_high_move']}, develop {r['develop_move']}, "
              f"on {r['on_move']}, unnarrowed {r['unnarrowed_move']}")
    ok = not (off_bad or unmarked or any(k in differ for k in others) or NARROWED & differ or wrong)
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    step = sys.argv[1]
    compare() if step == "compare" else {"prepare": prepare, "table": table}[step](sys.argv[2])
