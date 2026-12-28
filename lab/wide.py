"""wide.py input: budgets 2,000 to 62,000 for every position of the replay and every known mate of three or more.
wide.py keep ROWS: the cuts whose standing fail high has a mate score, or is scored above by the cut pass, by another move than
the last depth's move."""
import csv
import sys

DATA = "docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data"
if sys.argv[1] == "input":
    budgets = [int(2000 * 1.1 ** i) for i in range(37)]
    seen = {}
    for r in csv.DictReader(open(f"{DATA}/replay.tsv"), delimiter="\t"):
        seen.setdefault((r["evaluator"], r["fen"]), r["id"])
    for l in open("lab/mates.tsv"):
        fen, mate = l.rstrip("\n").split("\t")[:2]
        if int(mate) >= 3:
            for ev in ("classical", "nnue"):
                seen.setdefault((ev, fen), "mate-" + mate)
    for (ev, fen), name in seen.items():
        for b in budgets:
            print(ev, name, b, fen, sep="\t")
    # the two pinned positions whose cuts moved, close to their old budgets
    for name, fen, budgets in (("third", "1k4r1/2r1bp1p/2B1p2q/N4p1N/Pp1p1P2/3P1QP1/7P/5RK1 w - - 1 29", range(4000, 24000, 40)),
                               ("mate", "r1bq4/ppp1nprp/8/2bk2B1/P2pN3/3Q4/1PP2PPP/R3R1K1 w - - 0 1", range(400, 12000, 20))):
        for b in budgets:
            print("nnue", name, b, fen, sep="\t")
else:
    for path in sys.argv[2:]:
        source = open(path.replace("lab-out/", "").replace(".tsv", "")).read().splitlines()
        for l, given in zip(open(path), source):
            r = l.rstrip("\n").split("\t")
            m, ms, pref, cuts, aborted = r[7], r[8], r[9], r[11], r[13]
            if aborted != "true" or m == "-" or m == pref:
                continue
            kind = "MATE" if abs(int(ms)) >= 99744 else "OUTRANKED" if int(cuts) > int(ms) \
                else "THIRD" if r[10] not in ("-", m, pref) and r[3] == r[10] else None
            if kind:
                print(kind, given.split("\t")[3], *r, sep="\t")
