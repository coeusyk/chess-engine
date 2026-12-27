"""compare591.py OUT: judges the replay runs in OUT against the recorded table, by the rule fixed in the preregistration."""
import csv
import sys

DATA = "docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data/"
FIELDS = ("move", "score", "bound", "depth", "report", "nodes", "pvlen", "line")
SAME = ("move", "score", "depth", "nodes")
out = sys.argv[1]


def run(name):
    rows = (line.rstrip("\n").split("\t") for line in open(f"{out}/out-{name}.tsv"))
    return {tuple(r[:3]): dict(zip(FIELDS, r[3:])) for r in rows}


def differ(a, b, fields=SAME):
    assert set(a) == set(b), "different cuts"
    return [k for k in a if any(a[k][f] != b[k][f] for f in fields)]


table = {(r["evaluator"], r["id"], r["budget"]): r
         for r in csv.DictReader(open(DATA + "merged/replay-merged.tsv"), delimiter="\t")}
recorded = lambda build: {k: {f: r[f"{build}_{f}"] for f in FIELDS[:-2]} for k, r in table.items()}
base, off, on, noclock = run("base"), run("off"), run("on"), run("noclock")
recorded_fields = ("move", "score", "bound", "depth", "report", "nodes")
failures = 0


def judge(label, bad):
    global failures
    failures += len(bad) > 0
    print(f"{label}: {len(bad)} differ", *bad[:5])


print(f"cuts {len(base)}")
judge("1 develop against the recorded develop columns", differ(base, recorded("develop"), recorded_fields))
judge("2 key off, clock set, against develop", differ(off, base, SAME + ("bound", "report", "pvlen", "line")))
judge("3 key on, no clock, against develop", differ(noclock, base, SAME + ("bound", "report", "pvlen", "line")))
judge("4 key on, clock set, against the recorded on columns", differ(on, recorded("on"), recorded_fields))
runs = {"base": base, "off": off, "on": on, "noclock": noclock}
judge("5 lines wrong", [(n, k) for n, r in runs.items() for k in r if r[k]["report"] != "ok"])

bounds = [k for k in on if on[k]["bound"] == "1"]
print(f"marked bounds, key on, clock set: {len(bounds)}; with a ponder move in the line: "
      f"{sum(int(on[k]['pvlen']) > 1 for k in bounds)}; develop had one on the same cuts: "
      f"{sum(int(base[k]['pvlen']) > 1 for k in bounds)}")

for variant in ("multipv", "searchmoves"):
    b, c = run(f"base-{variant}"), run(f"on-{variant}")
    marked = [k for k in c if c[k]["bound"] == "1"]
    print(f"{variant}: cuts {len(c)}, marked bounds {len(marked)}")
    judge(f"{variant} unmarked candidate against develop", [k for k in differ(c, b) if c[k]["bound"] != "1"])
    judge(f"{variant} marked bound that names develop's move", [k for k in marked if c[k]["move"] == b[k]["move"]])
    judge(f"{variant} lines wrong (develop or candidate)", [k for k in c if c[k]["report"] != "ok" or b[k]["report"] != "ok"])

print("PASS" if not failures else f"FAIL ({failures} criteria)")
