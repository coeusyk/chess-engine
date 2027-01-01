"""Stage 1 of the fail-low time extension: clocked decisions, frozen selection, bounded reference scoring.

    python stage1.py --ref REF.jar --cand CAND.jar --pgn GAMES.pgn --stockfish SF.exe --java-bin DIR --out DIR --end EPOCH
    python stage1.py --selftest

Protocol: docs/engineering/2026-12-15-fail-low-time-extension.md. Run it under run_with_monitor.py and the host lock, after the
speed gate. The steps are:

1. Four runs of tools/time_diag_measure.py on the same 1,500 positions, in the order reference, candidate, candidate, reference.
2. selection.json, written and hashed before any scoring. A changed decision is an extended candidate search whose move differs
   from its captured deadline move, which is the answer the same search held when its base hard limit passed. Equal decisions of
   the two candidate runs count once. The order is the SHA-256 of position, deadline move and final move. The first 40 are scored.
3. Stockfish scores the two moves of each, each in a new process with a search restricted to that move, depth 24, at most 30 s.

summary.json applies the registered rules. Scores are centipawns for the side to move. There is no resume: the output folder must
be new, so one summary can only describe one pair of jars. No run or search starts after --end, and a decision that could not be
scored by then is unresolved.
"""
import argparse
import hashlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools"))

POSITIONS, CAP, DEPTH, SECONDS, LEVEL_CP, OVERRUN_MS, OVERHEAD = 1500, 40, 24, 30, 20, 20, 1.08
ORDER = ("ref-1", "cand-1", "cand-2", "ref-2")
MATE = 10_000


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(decision):
    return hashlib.sha256("|".join((decision["fen"], decision["deadline"], decision["final"])).encode()).hexdigest()


def select(runs):
    """Every distinct changed decision of the candidate runs, in scoring order, with what each run really played."""
    found = {}
    for name in ("cand-1", "cand-2"):
        for r in runs[name].values():
            if r["fail_low_extended"] == "true" and r["bestmove"] != r["fail_low_deadline_move"]:
                d = {"fen": r["fen"], "deadline": r["fail_low_deadline_move"], "final": r["bestmove"]}
                found.setdefault(key(d), dict(d, key=key(d), runs=[]))["runs"].append(name)
    out = [found[k] for k in sorted(found)]
    for d in out:
        d["played"] = {name: runs[name][d["fen"]]["bestmove"] if d["fen"] in runs[name] else None for name in ORDER}
    return out


def value(result):
    """Centipawns, or None for a search without an exact result at the requested depth."""
    if result["status"] == "ok":
        return result["score"]
    if result["status"] == "mate":
        n = result["score"]
        return MATE - n if n > 0 else -MATE - n
    return None


def verdict(deadline, final):
    a, b = value(deadline), value(final)
    if a is None or b is None:
        return "unresolved", None
    return ("better" if b - a > LEVEL_CP else "worse" if a - b > LEVEL_CP else "level"), b - a


def differ(a, b, fens):
    return sum(a[f]["bestmove"] != b[f]["bestmove"] for f in fens)


def timing(runs):
    fens = sorted(set.intersection(*(set(runs[n]) for n in ORDER)))
    mean = {n: statistics.mean(float(runs[n][f]["elapsed_ms"]) for f in fens) for n in ORDER}
    ref, cand = (mean["ref-1"] + mean["ref-2"]) / 2, (mean["cand-1"] + mean["cand-2"]) / 2
    out = {"positions_in_all_runs": len(fens), "records": {n: len(runs[n]) for n in ORDER},
           "mean_ms": {n: round(v, 2) for n, v in mean.items()}, "time_ratio": round(cand / ref, 4),
           "reference_run_ratio": round(mean["ref-2"] / mean["ref-1"], 4)}
    pairs = {"ref-1/ref-2": ("ref-1", "ref-2"), "cand-1/cand-2": ("cand-1", "cand-2"), "ref-1/cand-1": ("ref-1", "cand-1"),
             "ref-2/cand-2": ("ref-2", "cand-2"), "ref-1/cand-2": ("ref-1", "cand-2"), "ref-2/cand-1": ("ref-2", "cand-1")}
    out["different_move_share"] = {k: round(differ(runs[a], runs[b], fens) / len(fens), 4) for k, (a, b) in pairs.items()}
    for n in ("cand-1", "cand-2"):
        rs = list(runs[n].values())
        ext = [r for r in rs if r["fail_low_extended"] == "true"]
        extra = sorted(max(0.0, float(r["elapsed_ms"]) - float(r["hard_ms"])) for r in ext)
        out[n] = {"extended": len(ext), "extended_share": round(len(ext) / len(rs), 4),
                  "changed_move": sum(r["bestmove"] != r["fail_low_deadline_move"] for r in ext),
                  "extra_ms_total": round(sum(extra), 1),
                  "extra_share_of_time": round(sum(extra) / sum(float(r["elapsed_ms"]) for r in rs), 4),
                  "extra_ms_median_max": [statistics.median(extra), extra[-1]] if extra else None,
                  "extra_ms_deciles": [round(v, 1) for v in statistics.quantiles(extra, n=10, method="inclusive")] if len(extra) > 1 else None,
                  "overruns": sum(float(r["elapsed_ms"]) > float(r["fail_low_hard_ms"]) + OVERRUN_MS for r in rs)}
    out["past_base_limit_without_extension"] = {
        n: sum(float(r["elapsed_ms"]) > float(r["hard_ms"]) + OVERRUN_MS for r in runs[n].values()
               if r.get("fail_low_extended") != "true") for n in ORDER}
    return out


def decide(times, scored):
    count = {v: sum(d["verdict"] == v for d in scored) for v in ("better", "worse", "level", "unresolved")}
    judged = len(scored) - count["unresolved"]
    deltas = [d["delta"] for d in scored if d["delta"] is not None and abs(d["delta"]) < MATE // 2]
    failed = []
    if times["time_ratio"] > OVERHEAD:
        failed.append("time per move")
    if times["cand-1"]["overruns"] + times["cand-2"]["overruns"]:
        failed.append("overrun")
    if judged >= 10 and count["better"] < count["worse"]:
        failed.append("more changed moves worse than better")
    result = "FAIL" if failed else "INCONCLUSIVE" if judged < 10 or count["unresolved"] > judged else "PASS"
    return {"result": result, "failed": failed, "scored": len(scored), "judged": judged, **count,
            "mean_delta_cp_without_mates": round(statistics.mean(deltas), 1) if deltas else None,
            "median_delta_cp_without_mates": statistics.median(deltas) if deltas else None}


def measure(args):
    import time_diag_measure
    runs = {}
    for name in ORDER:
        path = args.out / f"{name}.json"
        started = time.time()
        if started > args.end:
            raise SystemExit("budget used up before " + name)
        jar = args.ref if name.startswith("ref") else args.cand
        time_diag_measure.main([str(jar), str(path), "--pgn", str(args.pgn), "--replayer-jar", str(args.ref),
                                "--count", str(args.positions)])
        print(name, "seconds", round(time.time() - started, 1), flush=True)
        records = json.loads(path.read_text(encoding="ascii"))["records"]
        runs[name] = {r["fen"]: r for r in records}
    return runs


def score(args, selection):
    import external_match
    import external_replay
    end = time.monotonic() + args.end - time.time()

    def idle(_):  # the match floor of the imported client is 8,192 MiB, a single reference process needs the benchmark floor
        if external_match.free_memory_mib() < 4096:
            raise external_replay.x1.GateFailure("Insufficient host memory")

    external_replay.idle = idle
    out = []
    with (args.out / "scored.jsonl").open("w", encoding="ascii") as log:
        for d in selection[:CAP]:
            results = []
            for side in ("deadline", "final"):
                try:
                    results.append(external_replay.search([str(args.stockfish)], {"Hash": 64, "Threads": 1},
                                                          "position fen " + d["fen"], DEPTH, d[side], SECONDS, end))
                except (TimeoutError, RuntimeError) as error:  # the deadline, the memory gate or a broken search
                    results.append({"status": type(error).__name__})
            v, delta = verdict(*results)
            for r in results:
                r.pop("previous", None)
            out.append(dict(d, verdict=v, delta=delta, scores=results))
            log.write(json.dumps(out[-1]) + "\n")
            log.flush()
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for name in ("ref", "cand", "pgn", "stockfish", "java-bin", "out"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--end", type=float, help="epoch seconds after which no new step starts")
    p.add_argument("--positions", type=int, default=POSITIONS)
    p.add_argument("--selftest", action="store_true")
    args = p.parse_args()
    if args.selftest:
        return selftest()
    if args.end is None:
        p.error("--end is required")
    args.out.mkdir(parents=True)  # fails on an existing folder
    if args.java_bin:
        os.environ["PATH"] = str(args.java_bin) + os.pathsep + os.environ["PATH"]
    identity = {n: sha256(getattr(args, n)) for n in ("ref", "cand", "pgn", "stockfish")}
    (args.out / "identity.json").write_text(json.dumps(identity, indent=1) + "\n", encoding="ascii")
    runs = measure(args)
    times = timing(runs)
    print(json.dumps(times, indent=1), flush=True)
    selection = select(runs)
    frozen = args.out / "selection.json"
    frozen.write_text(json.dumps(selection, indent=1) + "\n", encoding="ascii")
    print("selection", len(selection), "sha256", sha256(frozen), flush=True)
    scored = score(args, selection)
    result = {"identity": identity, "selection_sha256": sha256(frozen), "changed_decisions": len(selection),
              "timing": times, "decisions": decide(times, scored)}
    (args.out / "summary.json").write_text(json.dumps(result, indent=1) + "\n", encoding="ascii")
    print(json.dumps(result["decisions"], indent=1))
    return 0


def selftest():
    def rec(fen, move, elapsed=100, extended="false", deadline="-"):
        return {"fen": fen, "bestmove": move, "elapsed_ms": str(elapsed), "hard_ms": "200", "fail_low_hard_ms": "300",
                "fail_low_extended": extended, "fail_low_deadline_move": deadline}
    runs = {"ref-1": {"A": rec("A", "a1a2"), "B": rec("B", "b1b2")}, "ref-2": {"A": rec("A", "a1a3"), "B": rec("B", "b1b2")},
            "cand-1": {"A": rec("A", "a1a3", 250, "true", "a1a2"), "B": rec("B", "b1b2", 310, "true", "b1b2")},
            "cand-2": {"A": rec("A", "a1a3", 260, "true", "a1a2"), "B": rec("B", "b1b2")}}
    chosen = select(runs)
    assert [(d["fen"], d["deadline"], d["final"], d["runs"]) for d in chosen] == [("A", "a1a2", "a1a3", ["cand-1", "cand-2"])]
    assert chosen[0]["played"] == {"ref-1": "a1a2", "cand-1": "a1a3", "cand-2": "a1a3", "ref-2": "a1a3"}
    t = timing(runs)
    assert t["cand-1"]["extended"] == 2 and t["cand-1"]["changed_move"] == 1 and t["cand-1"]["overruns"] == 0
    assert t["different_move_share"]["ref-1/ref-2"] == 0.5 and t["time_ratio"] == 2.3
    ok = lambda s: {"status": "ok", "score": s}
    assert verdict(ok(-100), ok(0)) == ("better", 100) and verdict(ok(0), ok(-21)) == ("worse", -21)
    assert verdict(ok(0), ok(20)) == ("level", 20) and verdict(ok(0), {"status": "capped"}) == ("unresolved", None)
    assert verdict({"status": "mate", "score": -3}, {"status": "mate", "score": -9}) == ("level", 6)
    good = dict(t, time_ratio=1.05)
    rows = [{"verdict": "better", "delta": 50}] * 6 + [{"verdict": "worse", "delta": -40}] * 4
    assert decide(good, rows)["result"] == "PASS" and decide(good, rows[:9])["result"] == "INCONCLUSIVE"
    assert decide(good, [{"verdict": "worse", "delta": -40}] * 10)["failed"] == ["more changed moves worse than better"]
    unsure = [{"verdict": "unresolved", "delta": None}] * 11
    assert decide(good, rows + unsure[:10])["result"] == "PASS" and decide(good, rows + unsure)["result"] == "INCONCLUSIVE"
    assert decide(t, rows)["failed"] == ["time per move"]
    print("selftest passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
