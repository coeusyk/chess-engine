"""table.py RUNS CASES OUT: one row per cut, develop a417664c beside the candidate (clock set) and the logger."""
import glob
import sys

FIELDS = ("move", "score", "bound", "depth", "report", "nodes")


def run(name):
    rows = (line.rstrip("\n").split("\t") for line in open(f"{sys.argv[1]}/out-{name}.tsv"))
    return {tuple(r[:3]): r[3:9] for r in rows}


base, on = run("base"), run("on")
cases = {}
for part in sorted(glob.glob(f"{sys.argv[2]}/cases-*.tsv")):
    for line in open(part):
        f = line.rstrip("\n").split("\t")
        cases[tuple(f[:3])] = f[7:12]
with open(sys.argv[3], "w") as out:
    out.write("\t".join(["evaluator", "id", "budget"] + [f"develop_{c}" for c in FIELDS] + [f"on_{c}" for c in FIELDS]
                        + ["fail_high_move", "fail_high_score", "last_depth_move", "cut_move", "cut_score"]) + "\n")
    for k in sorted(base):
        out.write("\t".join([*k, *base[k], *on[k], *cases[k]]) + "\n")
changed = [k for k in base if on[k][:2] != base[k][:2]]
d = [int(on[k][1]) - int(base[k][1]) for k in changed]
print(f"changed cuts {len(changed)}; bound above develop's score {sum(x > 0 for x in d)}, equal {sum(x == 0 for x in d)}, "
      f"below {sum(x < 0 for x in d)}; median difference {sorted(d)[len(d) // 2]}")
a = [(int(base[k][1]), int(on[k][1])) for k in changed]
print("crosses -400:", sum((x <= -400) != (y <= -400) for x, y in a), "crosses +400:", sum((x >= 400) != (y >= 400) for x, y in a),
      "leaves the draw band:", sum(abs(x) <= 10 < abs(y) for x, y in a), "enters it:", sum(abs(y) <= 10 < abs(x) for x, y in a))
