"""Recomputes the numbers of the record from the files in this folder. Standard library only, no engine. Run: python3 check.py"""
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
OLD = HERE.parent / "2026-12-25-external-research-review-data" / "mated-scores"
FIELDS = ("type search event fen ply depth score alpha beta futility capture late skipped searched direct_singular "
          "under_singular raw_eval corrected_eval iteration line root claim bound stored corr_before corr_after").split()
failures = 0


def table(name):
    with open(HERE / name, newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def events(evaluator):
    with open(HERE / f"events-{evaluator}.tsv") as f:
        return [dict(zip(FIELDS, l.rstrip("\n").split("\t"))) for l in f if l[0] in "SA"]


def check(what, got, want):
    global failures
    failures += got != want
    print("ok  " if got == want else "FAIL", what + ":", got, "" if got == want else f"(expected {want})")


verdict = {(r["fen"], int(r["plies"])): r["verdict"] for r in table("source-claims.tsv")}
later = {r["fen"]: r["verdict"] for r in table("refuted-claims-at-8-plies.tsv")}
counters = {r["counter"]: {k: int(v) for k, v in r.items() if k != "counter"} for r in table("counters.tsv")}


def sources(evaluator):
    out = []
    for r in events(evaluator):
        if r["type"] == "S":
            plies = 100_000 + int(r["score"]) - int(r["ply"])
            rule = "both" if r["futility"] != "0" and r["capture"] != "0" else "futility" if r["futility"] != "0" else "capture"
            window = "mated alpha" if int(r["alpha"]) <= -99_872 else "ordinary"
            out.append((r, plies, rule, window, verdict[r["fen"], plies]))
    return out


print("Reproduction of the original log")
classical, empyrean = sources("classical"), sources("empyrean-1")
old = [l.rstrip("\n").split("\t") for l in open(OLD / "events.tsv")]
old = [o for o in old if o[0] != "fen"]
new = [[r[k] for k in ("fen", "ply", "depth", "score", "alpha", "futility", "capture")] for r, *_ in classical]
check("rows, same content and order", (len(new), [o[:7] for o in old] == new), (89, True))
archived = [l.rstrip("\n").split("\t") for l in open(OLD / "original-verdicts.tsv")][1:]
check("verdicts equal to the archived solver", (len(archived), all(verdict[r[3], -2 * int(r[4])] == r[0] for r in archived)), (70, True))

print("\nSource nodes, 298 searches of 200,000 nodes")
check("classical by rule, window, verdict", dict(sorted(Counter(s[2:] for s in classical).items())), {
    ("both", "ordinary", "FALSE"): 25, ("capture", "mated alpha", "FALSE"): 13, ("capture", "mated alpha", "TRUE"): 17,
    ("futility", "ordinary", "FALSE"): 27, ("futility", "ordinary", "TRUE"): 7})
check("empyrean-1 by rule, window, verdict", dict(sorted(Counter(s[2:] for s in empyrean).items())), {
    ("both", "ordinary", "FALSE"): 71, ("both", "ordinary", "TRUE"): 4, ("capture", "mated alpha", "FALSE"): 7,
    ("capture", "mated alpha", "TRUE"): 34, ("futility", "ordinary", "FALSE"): 94, ("futility", "ordinary", "TRUE"): 12})
for name, rows, want in (("classical", classical, (54, 11)), ("empyrean-1", empyrean, (122, 50))):
    false = [s for s in rows if s[4] == "FALSE"]
    check(f"{name} refuted rows: no mate within 8 plies, mated later",
          (sum(later.get(s[0]["fen"]) != "TRUE" for s in false), sum(later.get(s[0]["fen"]) == "TRUE" for s in false)), want)

print("\nClaims without a skipped move below them, up to 6 plies")
unmarked = table("unmarked-claims.tsv")
check("distinct claims", {e: sum(int(r["distinct_claims"]) for r in unmarked if r["evaluator"] == e) for e in ("classical", "empyrean-1")},
      {"classical": 40099, "empyrean-1": 38630})
check("refuted", sum(int(r["distinct_claims"]) for r in unmarked if r["verdict"] != "TRUE"), 0)

print("\nTable, correction history")
for run, cap, unproven in (("mixed-200k classical", 0.617, 156), ("mixed-200k empyrean-1", 0.590, 331),
                           ("bench-d13 classical", 0.657, 35), ("bench-d13 empyrean-1", 0.580, 102)):
    c = {k: v[run] for k, v in counters.items()}
    check(f"{run}: share of correction reads at the cap", round(c["correction reads, at the cap"] / c["correction reads"], 3), cap)
    check(f"{run}: updates by an unproven mate", c["correction updates, unproven mate"], unproven)

print("\nRoot")
root = table("root-claims.tsv")
check("root moves scored by an unproven mate", dict(sorted(Counter(r["verdict"] for r in root if r["what"] == "root move").items())),
      {"FALSE": 32, "TRUE": 144, "UNCHECKED": 11})
finals = [r for r in root if r["what"] == "root score"]
check("root scores that are mates: proven, unproven", Counter(r["unproven"] for r in finals), Counter({"0": 518, "1": 5}))
check("refuted root scores", [(r["run"], r["evaluator"], r["root"], r["score"]) for r in finals if r["verdict"] == "FALSE"],
      [("late-b-200k", "classical", "1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34", "99993")])

print("\nFiles")
sums = [l.split() for l in open(HERE / "SHA256SUMS")] if (HERE / "SHA256SUMS").exists() else []
bad = [n for h, n in sums if hashlib.sha256((HERE / n).read_bytes()).hexdigest() != h]
check(f"checksums of {len(sums)} files", bad, [])
sys.exit(failures > 0)
