"""Counts for the newly found mates of composition.tsv: how long develop reports them when it is given a larger budget.
The budgets differ on purpose, so this describes the positions and compares no builds at equal cost.
   python3 composition.py composition.tsv"""
import collections
import sys

rows = [line.rstrip("\n").split("\t") for line in open(sys.argv[1]) if line.strip() and not line.startswith("#")]
head, rows = rows[0], [dict(zip(rows[0], r)) for r in rows[1:]]


def kind(value, file):
    if value in ("-", ""):
        return "not found"
    return "exact" if int(value) == int(file) else "longer" if int(value) > int(file) else "shorter"


found = [r for r in rows if r["develop_6M"] != "-"]
print(f"newly found by the candidate at 1,000,000 calls: {len(rows)} (position and evaluator)")
print(f"develop at 6,000,000 calls reports {len(found)} of them, {len(rows) - len(found)} not")
print(f"  same mate distance as the candidate at 1,000,000: {sum(r['develop_6M'] == r['candidate_1M'] for r in found)}")
print(f"  longer than the file: develop {sum(kind(r['develop_6M'], r['file']) == 'longer' for r in found)}, "
      f"candidate {sum(kind(r['candidate_1M'], r['file']) == 'longer' for r in found)}")

longer = [r for r in rows if kind(r["candidate_1M"], r["file"]) == "longer"]
at6 = collections.Counter(kind(r["develop_6M"], r["file"]) for r in longer)
rest = [r for r in longer if r["develop_6M"] == "-"]
at40 = collections.Counter(kind(r["develop_40M"], r["file"]) for r in rest)
print(f"reported longer than the file by the candidate: {len(longer)}")
print(f"  develop at 6,000,000: {dict(at6)}")
print(f"  the {len(rest)} not found there, at 40,000,000: {dict(at40)}")
total = at6 + at40
total["not found"] = at40["not found"]
print(f"  develop over both budgets: longer {total['longer']}, exact {total['exact']}, not found {total['not found']}")
