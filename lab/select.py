"""Joins the shards' late rows and applies the caps: per evaluator the 60 smallest SHA-256 keys of class A (90 before
the screen, cut for run time, see the pre-registration), 30 of class B and every quiet row. Rows come out dearest
first, so that processes taking every 24th row get similar loads.
   python3 select.py OUT.tsv LATE.tsv... SUMMARY.json..."""
import json
import sys

CAP = {"A": 60, "B": 30, "quiet": 40}
cost = {(s["id"], s["eval"]): s["found"][0] for path in sys.argv[2:] if path.endswith(".json")
        for s in json.load(open(path, encoding="utf-8")) if s["found"]}
rows = sorted((line.rstrip("\n").split("\t") for path in sys.argv[2:] if path.endswith(".tsv")
               for line in open(path, encoding="utf-8")), key=lambda f: f[7])
taken, out = {}, []
for f in rows:
    group = (f[5], f[6])
    if f[6] not in CAP:
        continue
    taken[group] = taken.get(group, 0) + 1
    if taken[group] <= CAP[f[6]]:
        out.append(f)
out.sort(key=lambda f: -cost[f[0], f[5]])
open(sys.argv[1], "w", encoding="utf-8").write("".join("\t".join(f) + "\n" for f in out))
print("qualified", {"/".join(k): v for k, v in sorted(taken.items())}, "kept", len(out))
for half in "01":
    print("half", half, {g: sum(f[8] == half and f"{f[5]}/{f[6]}" == g for f in out)
                         for g in sorted({f"{f[5]}/{f[6]}" for f in out})})
for f in out:
    if f[6] == "quiet":
        print("quiet", f[5], f[0], f[3], "line", f[4])
