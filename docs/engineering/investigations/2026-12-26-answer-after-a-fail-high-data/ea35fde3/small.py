"""Input of Cases.java: every Classical position of the replay at budgets below 1,000 nodes, where a timed search reads its clock at every poll."""
import csv

seen = {}
for r in csv.DictReader(open("docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data/replay.tsv"), delimiter="\t"):
    if r["evaluator"] == "classical":
        seen.setdefault(r["fen"], r["id"])
for fen, name in seen.items():
    for budget in range(300, 960, 20):
        print("classical", name, budget, fen, sep="\t")
