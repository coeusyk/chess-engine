"""compare591.py of lab/e-591 with its comparisons against the recorded table turned into comparisons with a417664c."""
import csv
import sys

FIELDS = ("move", "score", "bound", "depth", "report", "nodes", "pvlen", "line")
SAME = ("move", "score", "depth", "nodes")
out = sys.argv[1]


def run(name):
    rows = (line.rstrip("\n").split("\t") for line in open(f"{out}/out-{name}.tsv"))
    return {tuple(r[:3]): dict(zip(FIELDS, r[3:])) for r in rows}


def differ(a, b, fields=SAME):
    assert set(a) == set(b), "different cuts"
    return [k for k in a if any(a[k][f] != b[k][f] for f in fields)]


failures = 0


def judge(label, bad):
    global failures
    failures += len(bad) > 0
    print(f"{label}: {len(bad)} differ", *bad[:5])


base, off, on, noclock = run("base"), run("off"), run("on"), run("noclock")
print(f"cuts {len(base)}")
judge("2 key off, clock set, against develop", differ(off, base, SAME + ("bound", "report", "pvlen", "line")))
judge("3 key on, no clock, against develop", differ(noclock, base, SAME + ("bound", "report", "pvlen", "line")))
judge("5 lines wrong", [(n, k) for n, r in {"base": base, "off": off, "on": on, "noclock": noclock}.items()
                        for k in r if r[k]["report"] != "ok"])
changed = differ(on, base)
judge("key on differs from develop without a marked bound or with develop's move",
      [k for k in changed if on[k]["bound"] != "1" or on[k]["move"] == base[k]["move"]])
bounds = [k for k in on if on[k]["bound"] == "1"]
print(f"key on differs from develop: {len(changed)}; marked bounds: {len(bounds)}; with a ponder move: "
      f"{sum(int(on[k]['pvlen']) > 1 for k in bounds)}; develop had one on the same cuts: "
      f"{sum(int(base[k]['pvlen']) > 1 for k in bounds)}")
for ev in ("classical", "nnue"):
    print(f"  {ev}: cuts {sum(k[0] == ev for k in on)}, changed {sum(k[0] == ev for k in changed)}")

for variant in ("multipv", "searchmoves"):
    b, c = run(f"base-{variant}"), run(f"on-{variant}")
    marked = [k for k in c if c[k]["bound"] == "1"]
    print(f"{variant}: cuts {len(c)}, marked bounds {len(marked)}")
    judge(f"{variant} unmarked candidate against develop", [k for k in differ(c, b) if c[k]["bound"] != "1"])
    judge(f"{variant} marked bound that names develop's move", [k for k in marked if c[k]["move"] == b[k]["move"]])
    judge(f"{variant} lines wrong (develop or candidate)", [k for k in c if c[k]["report"] != "ok" or b[k]["report"] != "ok"])

# The cuts of the study, on the new trees. The set was chosen on 722c336a, so this describes what moved.
old = {(r["evaluator"], r["id"], r["budget"]): r
       for r in csv.DictReader(open(sys.argv[2] + "/replay.tsv"), delimiter="\t")}
test = [k for k in old if old[k]["fail_high_move"]]
others = [k for k in old if not old[k]["fail_high_move"]]
print(f"study test cuts {len(test)}: changed {sum(k in set(changed) for k in test)}, "
      f"of those playing the study's failing move {sum(k in set(changed) and on[k]['move'] == old[k]['fail_high_move'] for k in test)}; "
      f"others {len(others)}: changed {sum(k in set(changed) for k in others)}")
print("PASS" if not failures else f"FAIL ({failures} criteria)")
