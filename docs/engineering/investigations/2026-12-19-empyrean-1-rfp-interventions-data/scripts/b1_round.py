"""Run one batch of slice B1 interventions in parallel (at most 8 single-thread processes) and summarise each search.

Usage: python b1_round.py ROUND_NAME   (the run list is RUNS below, chosen per round by the arguments after the name)
  python b1_round.py r1 C 60:I-S 60:R1 ...   run specs are POSID:KIND with KIND one of
     I-S (reverse futility off at S), I-R1/I-R2/I-R3 (reverse futility off at the random set of seed N),
     N-S (null move off at S), B-S (both off at S), and a leading JAR letter C or A.
  Specs take the form JAR:POSID:KIND, e.g. C:60:I-S. An optional suffix ":S2" uses the set file S2-POSID.txt (round 2).
Results go to b-work/runs/ROUND_NAME/ (the .out and .err of every run) and a one-line JSON per run in summary.jsonl.
"""
import concurrent.futures as cf
import json
import re
import subprocess
import sys
from pathlib import Path

import chess

TMP = Path.cwd()
POS = {}
for line in open("b-work/scripts/positions.tsv").read().splitlines()[1:]:
    i, name, fen, root, cd, iters = line.split("\t")
    POS[i] = dict(name=name, fen=fen, root=root, cdepth=int(cd))
JARS = {"C": "b-work/jars/diag-C.jar", "A": "b-work/jars/diag-A.jar"}
NET = "step1/empyrean-1.nnue"
SCORE = re.compile(r"score (cp|mate) (-?\d+)")
TRACE_ITERS = ",".join(str(i) for i in range(3, 20))


def summarise(fen, out):
    info = [l for l in open(out) if l.startswith("info") and " pv " in l and SCORE.search(l)]
    best = [l for l in open(out) if l.startswith("bestmove")]
    res = dict(bestmove=best[0].split()[1] if best else None, first_mate_depth=None, score_kind=None, value=None, depth=None,
               nodes=None, pv=[], pv_check=None)
    for l in info:
        k, v = SCORE.search(l).groups()
        d = re.search(r" depth (\d+)", l)
        if k == "mate" and int(v) > 0 and res["first_mate_depth"] is None:
            res["first_mate_depth"] = int(d.group(1)) if d else None
    allinfo = [l for l in open(out) if l.startswith("info") and " nodes " in l]
    if allinfo:
        res["nodes"] = int(re.search(r" nodes (\d+)", allinfo[-1]).group(1))
    if info:
        last = info[-1]
        k, v = SCORE.search(last).groups()
        res.update(score_kind=k, value=int(v), depth=int(re.search(r" depth (\d+)", last).group(1)),
                   pv=last.split(" pv ", 1)[1].split())
    # As the registered harness (step1.py): found is a positive mate score; the PV is then verified, truncated or wrong.
    res["found"] = res["score_kind"] == "mate" and (res["value"] or 0) > 0
    if res["found"]:
        board, plies, check = chess.Board(fen), 2 * res["value"] - 1, None
        for i, uci in enumerate(res["pv"]):
            mv = chess.Move.from_uci(uci)
            if mv not in board.legal_moves:
                check = "wrong"
                break
            board.push(mv)
            if board.is_checkmate():
                check = "verified" if i + 1 == plies else "wrong"
                break
        res["pv_check"] = check or ("truncated" if len(res["pv"]) < plies else "wrong")
    return res


def run(spec, rnd):
    parts = spec.split(":")
    jar, pid, kind = parts[0], parts[1], parts[2]
    setname = parts[3] if len(parts) > 3 else "S"
    pos = POS[pid]
    tag = f"{jar}-{pid}-{kind}" + ("" if setname == "S" else "-" + setname)
    outp = f"b-work/runs/{rnd}/{tag}"
    props = []
    if kind == "I-S":
        props = [f"diag.off.file=b-work/sets/{setname}-{pid}.txt", "diag.off.mode=rfp"]
    elif kind.startswith("I-R"):
        props = [f"diag.off.file=b-work/sets/R-{pid}-seed{kind[3:]}.txt", "diag.off.mode=rfp"]
    elif kind == "T1":  # reverse futility off at S only where the clearance is below 63 (CANDIDATE-PREREGISTRATION.md)
        props = [f"diag.off.file=b-work/sets/{setname}-{pid}.txt", "diag.off.mode=rfp", "diag.off.maxclear=63"]
    elif kind == "K":  # the candidate gate everywhere on the network path
        props = ["diag.rfp.minclear=63"]
    elif kind.startswith("I-M"):  # supplementary control matched on ply and depth, see build_matched.py
        props = [f"diag.off.file=b-work/sets/M-{pid}-seed{kind[3:]}.txt", "diag.off.mode=rfp"]
    elif kind == "N-S":
        props = [f"diag.off.file=b-work/sets/{setname}-{pid}.txt", "diag.off.mode=null"]
    elif kind == "B-S":
        props = [f"diag.off.file=b-work/sets/{setname}-{pid}.txt", "diag.off.mode=both"]
    elif kind != "BASE":
        raise ValueError(kind)
    if kind in ("I-S", "N-S", "B-S", "BASE", "T1", "K"):
        props += [f"diag.trace.root={pos['root']}", f"diag.trace.iters={TRACE_ITERS}", "diag.trace.maxPly=6",
                  "diag.trace.roots=true"]
    subprocess.run([sys.executable, "-I", "b-work/scripts/run_search.py", JARS[jar], NET, "nnue", pos["fen"], outp] + props,
                   check=True)
    r = summarise(pos["fen"], outp + ".out")
    r.update(spec=spec, round=rnd, jar=jar, position=pos["name"], run=kind, set=setname, root=pos["root"],
             mating_root_move_best=r["bestmove"] == pos["root"])
    return r


def main():
    rnd, specs = sys.argv[1], sys.argv[2:]
    Path(f"b-work/runs/{rnd}").mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(max_workers=8) as ex, open(f"b-work/runs/{rnd}/summary.jsonl", "a") as f:
        for r in ex.map(lambda s: run(s, rnd), specs):
            f.write(json.dumps(r) + "\n")
            f.flush()
            print(r["spec"], "found" if r["found"] else "not found", "first mate depth", r["first_mate_depth"], "final",
                  r["score_kind"], r["value"], "depth", r["depth"], "nodes", r["nodes"], "pv", r["pv_check"], "best",
                  r["bestmove"], flush=True)


if __name__ == "__main__":
    main()
