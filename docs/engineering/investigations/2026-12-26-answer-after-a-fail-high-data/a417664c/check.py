"""check.py RUNS CASES: the develop logger's reading of each cut against the outputs of the two builds."""
import glob
import sys

FIELDS = ("move", "score", "bound", "depth", "report", "nodes", "pvlen", "line")


def run(name):
    rows = (line.rstrip("\n").split("\t") for line in open(f"{sys.argv[1]}/out-{name}.tsv"))
    return {tuple(r[:3]): dict(zip(FIELDS, r[3:])) for r in rows}


base, on = run("base"), run("on")
same_as_base = wrong = rule = 0
why = {"case": 0, "mate_or_tb": 0, "same_as_last_depth": 0, "outranked": 0}
for part in sorted(glob.glob(f"{sys.argv[2]}/cases-*.tsv")):
    for line in open(part):
        f = line.rstrip("\n").split("\t")
        k = tuple(f[:3])
        move, score, depth, nodes, m, m_score, pref, cut_move, cut_score, _, aborted = f[3:14]
        b = base[k]
        same_as_base += (move, score, depth, nodes) == (b["move"], b["score"], b["depth"], b["nodes"])
        expected = (b["move"], b["score"], "0")
        if aborted == "true" and m != "-":
            why["case"] += 1
            if abs(int(m_score)) >= 100000 - 256:
                why["mate_or_tb"] += 1
            elif m == pref:
                why["same_as_last_depth"] += 1
            elif int(cut_score) > int(m_score):
                why["outranked"] += 1
            else:
                rule += 1
                expected = (m, m_score, "1")
        got = (on[k]["move"], on[k]["score"], on[k]["bound"])
        if got != expected:
            wrong += 1
            if wrong <= 5:
                print("differs", k, "expected", expected, "got", got, f)
print(f"cuts {len(base)}; logger build equals develop in move, score, depth and nodes on {same_as_base}")
print(f"cuts inside an iteration with a standing fail high: {why['case']}; of these not applied: mate or tablebase "
      f"{why['mate_or_tb']}, already the last depth's move {why['same_as_last_depth']}, higher score in the cut pass "
      f"{why['outranked']}; rule applies {rule}")
print(f"candidate differs from the logger's reading: {wrong}")
