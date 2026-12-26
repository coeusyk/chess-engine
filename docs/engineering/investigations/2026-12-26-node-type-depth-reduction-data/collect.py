"""Copies the results of the qualification into this folder. Run from the repository root with the evidence folder as the
argument: python3 docs/engineering/investigations/2026-12-26-node-type-depth-reduction-data/collect.py EVIDENCE
It reads EVIDENCE/tactics/*.jsonl, EVIDENCE/parity/*.json and EVIDENCE/recheck-lost-*.jsonl."""
import glob, json, math, sys
from pathlib import Path

E = Path(sys.argv[1])
OUT = Path(__file__).parent


def rows(pattern):
    return [json.loads(line) for f in sorted(glob.glob(str(E / pattern))) for line in open(f)]


def table(name, header, body):
    with open(OUT / name, "w", newline="") as f:
        f.write("\t".join(header) + "\n")
        for r in body:
            f.write("\t".join("" if v is None else str(v) for v in r) + "\n")


screen = []
for build in ("base", "cand"):
    for ev in ("classical", "nnue"):
        for r in rows(f"tactics/{build}-{ev}-*.jsonl"):
            screen.append([build, ev, r["id"], r.get("mate"), r.get("kind"), r.get("value"), r.get("depth"),
                           r.get("bestmove"), int(bool(r.get("legal"))), int("error" in r), r.get("pv_check")])
screen.sort(key=lambda r: (r[0], r[1], r[2]))
table("screen.tsv", "build evaluator id known_mate_in kind value depth bestmove legal error line_check".split(), screen)

recheck = []
for ev in ("classical", "nnue"):
    for r in rows(f"recheck-lost-{ev}.jsonl"):
        recheck.append([ev, r["build"], r["id"], r["mate"], r.get("kind"), r.get("value"), r.get("depth"),
                        r.get("bestmove"), r.get("pv_check"), r["fen"]])
recheck.sort(key=lambda r: (r[0], r[2], r[1]))
table("recheck-lost.tsv", "evaluator build id known_mate_in kind value depth bestmove line_check fen".split(), recheck)

found = lambda r: r[4] == "mate" and (r[5] or 0) > 0
summary = []
for ev in ("classical", "nnue"):
    ref = {r[2]: r for r in screen if r[0] == "base" and r[1] == ev}
    cand = {r[2]: r for r in screen if r[0] == "cand" and r[1] == ev}
    assert ref.keys() == cand.keys() and len(ref) == 1070
    known = [i for i in ref if ref[i][3]]
    lost = [i for i in known if found(ref[i]) and not found(cand[i])]
    won = [i for i in known if found(cand[i]) and not found(ref[i])]
    n, k = len(lost) + len(won), min(len(lost), len(won))
    p = min(1.0, 2 * sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n) if n else 1.0
    short = [i for i in known if ref[i][3] <= 3]
    summary.append([ev, len(known), sum(found(ref[i]) for i in known), sum(found(cand[i]) for i in known), len(lost),
                    len(won), f"{p:.2g}", len(short), sum(found(ref[i]) for i in short),
                    sum(found(cand[i]) for i in short), sum(ref[i][3] <= 3 for i in lost)])
table("screen-summary.tsv", ("evaluator known_mates develop candidate lost gained sign_test_p short_mates "
                             "short_develop short_candidate short_lost").split(), summary)

parity = []
for ev in ("classical", "nnue"):
    P = lambda name: json.load(open(E / "parity" / f"{name}-{ev}.json"))
    base, off, on = P("base"), P("off"), P("on")
    for i, (b, o, c) in enumerate(zip(base, off, on)):
        parity.append([ev, i + 1, b["nodes"], int(o["lines"] == b["lines"]), c["nodes"], b["lines"][-1].split()[1],
                       c["lines"][-1].split()[1], b["fen"]])
table("bench.tsv", "evaluator position develop_nodes key_off_identical candidate_nodes develop_move candidate_move fen".split(),
      parity)
for name in ("screen.txt", "changed-mates.tsv", "alloc.txt", "depth.txt"):
    (OUT / name).write_bytes((E / name).read_bytes())
for r in summary:
    print(r)
for ev in ("classical", "nnue"):
    part = [r for r in parity if r[0] == ev]
    print(ev, "key off identical", sum(r[3] for r in part), "of", len(part), "nodes", sum(r[2] for r in part), "->",
          sum(r[4] for r in part), "moves changed", sum(r[5] != r[6] for r in part))
