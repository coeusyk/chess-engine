#!/usr/bin/env python3
"""Exact-zero score probe (Phase 23, Invariant, issue #287).

The external-loss replay found iterations whose root score is exactly 0 (16 of 358 finished iterations at depth 10 or more, in 7
positions). That does not say a repetition caused them. This probe asks, for each such (position, depth), what the zero depends on,
without changing the engine, by searching it again in fresh processes:

    reference   the replay's own setting. Must reproduce the zero, otherwise nothing below is read.
    history     the same search with the position as a bare FEN, no game history. A zero that goes away depends on the history.
    draws       Contempt 100 and CONTEMPT_THRESHOLD 0, so a repetition or fifty-move draw scores -100 or +100 for the side that
                is ahead instead of 0. A zero that changes means draw nodes reach the root score.
    control     Contempt 100 with the default threshold (150), so near equal draws still score 0. It separates "the tree changed
                because of contempt" from "draw nodes were reached".

The rule is fixed here, before any search runs, and the probe prints it with the result:

    draw-derived     reference is 0 and draws is not 0 (and control is 0), so the zero came from draw nodes.
    history-bound    reference is 0, draws is 0, and history is not 0.
    not draw-derived reference, history, draws and control are all 0, so a draw score is not what produced it (a genuine
                     equal evaluation, a stalemate, or a draw the contempt rule leaves at 0).
    unclear          anything else, including a reference that did not reproduce or a search that did not finish.

Run from the repository root with tools/external-engines.json present. Records hold hashes and relative names, never a host path.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2026-12-06-v070-parameter-quality-assessment-data"))
import x1_probe as probe  # noqa: E402
import x1_summarize as summ  # noqa: E402

BASE = {"EvalType": "Classical", "Hash": 64, "Threads": 1, "OwnBook": "false", "SyzygyOnline": "false"}
VARIANTS = {
    "reference": {"options": {}, "overrides": None, "fen_only": False},
    "history": {"options": {}, "overrides": None, "fen_only": True},
    "draws": {"options": {"Contempt": 100}, "overrides": {"CONTEMPT_THRESHOLD": 0}, "fen_only": False},
    "control": {"options": {"Contempt": 100}, "overrides": None, "fen_only": False},
}


def zero_iterations(results_path):
    seen = set()
    for line in Path(results_path).read_text().splitlines():
        r = json.loads(line)
        if r.get("kind") != "vex_depth" or r.get("skipped"):
            continue
        pid = r["key"].split("|")[0]
        for it in summ.finished(r):
            if it["depth"] >= 10 and it["score_kind"] == "cp" and it["score"] == 0:
                seen.add((pid, it["depth"]))
    return sorted(seen)


def load_positions(path):
    rows = [line.split("\t") for line in Path(path).read_text().splitlines()]
    return {r[0]: dict(zip(rows[0], r)) for r in rows[1:]}


def run(args, pos, depth, variant, work_dir):
    spec = VARIANTS[variant]
    argv = [args.java, "--add-modules", "jdk.incubator.vector", "-jar", probe.winpath(args.vex_jar)]
    if spec["overrides"]:
        path = Path(work_dir) / f"overrides-{variant}.txt"
        path.write_text("".join(f"{k}={v}\n" for k, v in spec["overrides"].items()))
        argv += ["--param-overrides", probe.winpath(path)]
    engine = probe.Uci(argv)
    try:
        engine.handshake({**BASE, **spec["options"]})
        engine.send("ucinewgame")
        engine.send("isready")
        engine.read_until(lambda s: s == "readyok", 60)
        engine.send("position fen " + pos["fen"] if spec["fen_only"]
                    else "position startpos" + (" moves " + pos["uci_history"] if pos["uci_history"] else ""))
        engine.send("isready")
        engine.read_until(lambda s: s == "readyok", 60)
        t0 = time.monotonic()
        engine.send(f"go depth {depth}")
        lines, best = engine.read_until(lambda s: s.startswith("bestmove"), args.cap)
        capped = best is None
        if capped:
            engine.send("stop")
            more, best = engine.read_until(lambda s: s.startswith("bestmove"), 15)
            lines += more
        wall = time.monotonic() - t0
    finally:
        engine.close()
    infos = [i for i in map(probe.parse_info, lines) if i and "bound" not in i]
    at_depth = [i for i in infos if i["depth"] == depth]
    last = at_depth[-1] if at_depth else {}
    done = (not capped) and bool(at_depth)
    return {"completed": done, "score": last.get("score") if (done and last.get("score_kind") == "cp") else None,
            "score_kind": last.get("score_kind"), "nodes": last.get("nodes"),
            "bestmove": best.split()[1] if best and len(best.split()) > 1 else None, "wall_s": round(wall, 3),
            "pv": " ".join(last.get("pv", [])[:10]) if last else None}


def classify(r):
    ref, hist, draws, ctl = (r.get(v) for v in ("reference", "history", "draws", "control"))
    if any(x is None or not x["completed"] or x["score"] is None for x in (ref, hist, draws, ctl)) or ref["score"] != 0:
        return "unclear"
    if draws["score"] != 0 and ctl["score"] == 0:
        return "draw-derived"
    if draws["score"] == 0 and hist["score"] != 0:
        return "history-bound"
    if hist["score"] == 0 and draws["score"] == 0 and ctl["score"] == 0:
        return "not draw-derived"
    return "unclear"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions", required=True)
    ap.add_argument("--x1-results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--vex-jar", required=True)
    ap.add_argument("--java", required=True)
    ap.add_argument("--cap", type=int, default=180)
    ap.add_argument("--budget", type=int, default=1500)
    ap.add_argument("--skip-preflight", action="store_true")
    args = ap.parse_args()
    config = json.loads(Path(probe.CONFIG).read_text())
    sha = probe.sha256(args.vex_jar)
    if sha != config["vex"]["sha256"]:
        sys.exit("jar hash does not match the pin")
    Path(args.work_dir).mkdir(parents=True, exist_ok=True)
    positions = load_positions(args.positions)
    out = Path(args.out)
    done = {json.loads(l)["key"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
    gate = probe.preflight(30) if not args.skip_preflight else {"skipped": True}
    print("preflight", gate, flush=True)
    started = time.monotonic()
    results = {}
    for pid, depth in zero_iterations(args.x1_results):
        for variant in VARIANTS:
            key = f"{pid}|{depth}|{variant}"
            if key in done:
                rec = next(json.loads(l) for l in out.read_text().splitlines() if json.loads(l)["key"] == key)
            else:
                if probe.cutechess_running():
                    sys.exit("Cute Chess started. Stopping; the records so far are kept.")
                if time.monotonic() - started > args.budget:
                    sys.exit("time budget used. Stopping; the records so far are kept.")
                rec = run(args, positions[pid], depth, variant, args.work_dir)
                rec.update({"key": key, "position": pid, "depth": depth, "variant": variant, "vex_jar_sha256": sha})
                with open(out, "a") as fh:
                    fh.write(json.dumps(rec) + "\n")
                print(f"{key:44s} {rec['wall_s']:7.1f} s score {rec['score']} {'' if rec['completed'] else 'INCOMPLETE'}", flush=True)
            results.setdefault((pid, depth), {})[variant] = rec
    print()
    for (pid, depth), r in sorted(results.items()):
        print(f"{pid:16s} depth {depth:2d}  " + "  ".join(f"{v}={r[v]['score']}" for v in VARIANTS if v in r) + f"  -> {classify(r)}")


if __name__ == "__main__":
    main()
