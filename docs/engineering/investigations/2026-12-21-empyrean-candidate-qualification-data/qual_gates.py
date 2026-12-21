#!/usr/bin/env python3
"""Evaluate Task 3 tactical and endgame gates from mate_budgets.py and outcome_moves.py outputs (#562).

Subcommands:
  check-mates   --mates-json FILE --set qual-mates.jsonl --stockfish BIN --jar JAR --networks NAME=PATH,... --out OUT.json
                Checks every non-solution move with Stockfish 18 (`go mate N nodes 20000000 searchmoves <move>`),
                checks every printed mate shorter than N (`go mate <printed> nodes 20000000`, removing real shorter mates
                for all three networks), flags any mate printed for the wrong side or falsely shorter than shortest mate,
                re-searches any M2/M3 left unsolved by a candidate and solved by Empyrean I at 10,000,000 nodes (Hash 64),
                and computes exact one-sided McNemar p-values.
  check-endgame --empyrean FILE --candidate NAME=FILE ... --out OUT.json
                Checks overall endgame results kept (out if >= 15 fewer AND one-sided exact McNemar p < 0.05)
                and KPK (out if any KPK position loses its result).

One-sided exact McNemar p: with b = Empyrean I alone and c = candidate alone,
  p = sum_{k=b}^{b+c} C(b+c, k) * 0.5^(b+c).
"""
import argparse
import json
import math
import pathlib
import subprocess
import sys
from multiprocessing import Pool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "2026-12-21-empyrean-direction-study-verification-data"))
from outcome_moves import Engine  # noqa: E402

SF_NODES = 20_000_000
SHORT_MATE_NODES = 10_000_000


def exact_mcnemar_onesided(b: int, c: int) -> float:
    """P(X >= b) for X ~ Binomial(b + c, 0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    total = sum(math.comb(n, k) for k in range(b, n + 1))
    return total / (2 ** n)


def _sf_worker(job):
    exe, tasks = job
    p = subprocess.Popen(
        [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1
    )

    def send(s):
        p.stdin.write(s + "\n")
        p.stdin.flush()

    send("uci")
    while p.stdout.readline().strip() != "uciok":
        pass
    send("setoption name Threads value 1")
    send("setoption name Hash value 64")
    send("isready")
    while p.stdout.readline().strip() != "readyok":
        pass

    results = []
    for task in tasks:
        fen = task["fen"]
        mate_n = task["mate_n"]
        searchmove = task.get("searchmove")
        send("ucinewgame")
        send(f"position fen {fen}")
        cmd = f"go mate {mate_n} nodes {SF_NODES}"
        if searchmove:
            cmd += f" searchmoves {searchmove}"
        send(cmd)
        best_mate = None
        last_depth = None
        bestmove = None
        while True:
            raw = p.stdout.readline()
            if not raw:
                raise RuntimeError(f"Stockfish died on {task}")
            line = raw.strip()
            if line.startswith("info ") and " score mate " in line:
                parts = line.split()
                si = parts.index("score")
                if "lowerbound" not in parts and "upperbound" not in parts:
                    val = int(parts[si + 2])
                    if val > 0 and (best_mate is None or val < best_mate):
                        best_mate = val
                if "depth" in parts:
                    last_depth = int(parts[parts.index("depth") + 1])
            elif line.startswith("bestmove "):
                bestmove = line.split()[1]
                break
        results.append({**task, "proven_mate": best_mate, "depth": last_depth, "bestmove": bestmove})
    send("quit")
    p.wait(timeout=15)
    return results


def run_sf_tasks(exe: str, tasks: list[dict], workers: int = 6) -> list[dict]:
    if not tasks:
        return []
    workers = max(1, min(workers, len(tasks), 6))
    parts = [tasks[i::workers] for i in range(workers)]
    out = []
    with Pool(workers) as pool:
        for res in pool.map(_sf_worker, [(exe, part) for part in parts]):
            out.extend(res)
    return out


def cmd_check_mates(args):
    meta = {r["id"]: r for r in map(json.loads, open(args.set, encoding="utf-8")) if r["role"] == "attacker"}
    data = json.load(open(args.mates_json, encoding="utf-8"))
    by_net = {entry["network"]: {r["id"]: r for r in entry["rows"]} for entry in data}
    base_name = args.baseline
    assert base_name in by_net, f"baseline {base_name} not in {list(by_net)}"
    cands = [n for n in by_net if n != base_name]
    net_paths = dict(item.split("=", 1) for item in args.networks.split(","))

    # 1. Check every printed mate shorter than N across all networks
    shorter_tasks = {}
    for net, rows in by_net.items():
        for pid, r in rows.items():
            sc = r["score"]
            if sc and sc[0] == "mate" and 0 < sc[1] < r["m"]:
                prev = shorter_tasks.get(pid)
                if prev is None or sc[1] < prev["mate_n"]:
                    shorter_tasks[pid] = {"kind": "shorter", "id": pid, "fen": meta[pid]["fen"], "mate_n": sc[1]}

    # 2. Check every non-solution move played across all networks
    alt_tasks = {}
    for net, rows in by_net.items():
        for pid, r in rows.items():
            if not r["solution"] and r["move"] and r["move"] != "(none)":
                key = (pid, r["move"])
                if key not in alt_tasks:
                    alt_tasks[key] = {
                        "kind": "alt", "id": pid, "fen": meta[pid]["fen"],
                        "mate_n": r["m"], "searchmove": r["move"],
                    }

    print(f"Stockfish checks: {len(shorter_tasks)} shorter-mate checks, {len(alt_tasks)} alternative-move checks (workers={args.workers})", flush=True)
    sf_shorter = run_sf_tasks(args.stockfish, list(shorter_tasks.values()), workers=args.workers)
    sf_alt = run_sf_tasks(args.stockfish, list(alt_tasks.values()), workers=args.workers)

    # Real shorter mates -> removed for all networks
    removed_shorter = {}
    for res in sf_shorter:
        if res["proven_mate"] is not None and res["proven_mate"] <= res["mate_n"]:
            removed_shorter[res["id"]] = {
                "id": res["id"], "puzzle_m": meta[res["id"]]["exact_mate_in"],
                "checked_mate": res["mate_n"], "proven_mate": res["proven_mate"],
                "bestmove": res["bestmove"],
            }

    alt_proven = {(res["id"], res["searchmove"]): (res["proven_mate"] is not None and res["proven_mate"] <= res["mate_n"]) for res in sf_alt}

    # Build solved and false-mate tables on remaining positions
    active_ids = sorted(pid for pid in meta if pid not in removed_shorter)
    solved = {net: {} for net in by_net}
    false_mates = {net: [] for net in by_net}
    unproven_alts = {net: [] for net in by_net}
    for net, rows in by_net.items():
        for pid in active_ids:
            r = rows[pid]
            sc = r["score"]
            if sc and sc[0] == "mate":
                if sc[1] <= 0:
                    false_mates[net].append({"id": pid, "reason": "wrong_side", "score": sc, "m": r["m"], "move": r["move"]})
                elif sc[1] < r["m"]:
                    false_mates[net].append({"id": pid, "reason": "shorter_than_shortest", "score": sc, "m": r["m"], "move": r["move"]})
            if r["solution"]:
                solved[net][pid] = True
            elif alt_proven.get((pid, r["move"]), False):
                solved[net][pid] = True
            else:
                solved[net][pid] = False
                unproven_alts[net].append({"id": pid, "m": r["m"], "move": r["move"], "solution": meta[pid]["solution_uci"][0], "score": sc})

    # 3. Re-search M2/M3 unsolved by a candidate and solved by baseline at 10,000,000 nodes
    short_rechecks = {}
    short_sf_tasks = {}
    for cand in cands:
        recheck_ids = [
            pid for pid in active_ids
            if meta[pid]["exact_mate_in"] in (2, 3) and solved[base_name][pid] and not solved[cand][pid]
        ]
        short_rechecks[cand] = []
        if recheck_ids:
            print(f"Re-searching {len(recheck_ids)} M2/M3 misses for {cand} at {SHORT_MATE_NODES:,} nodes...", flush=True)
            eng = Engine(args.jar, net_paths[cand], raw=False, hash_mb=64)
            for pid in recheck_ids:
                move, score, depth = eng.go(meta[pid]["fen"], f"nodes {SHORT_MATE_NODES}")
                is_sol = (move == meta[pid]["solution_uci"][0])
                rec = {"id": pid, "m": meta[pid]["exact_mate_in"], "move": move, "score": score, "depth": depth, "solution": is_sol}
                short_rechecks[cand].append(rec)
                if not is_sol and move and move != "(none)":
                    key = (pid, move)
                    if key not in short_sf_tasks:
                        short_sf_tasks[key] = {
                            "kind": "short_alt", "id": pid, "fen": meta[pid]["fen"],
                            "mate_n": meta[pid]["exact_mate_in"], "searchmove": move,
                        }
                # Check false mate on re-search too
                if score and score[0] == "mate" and (score[1] <= 0 or score[1] < meta[pid]["exact_mate_in"]):
                    rec["check_shorter_or_wrong"] = True
            eng.quit()

    short_sf_res = run_sf_tasks(args.stockfish, list(short_sf_tasks.values()), workers=args.workers)
    short_alt_proven = {(res["id"], res["searchmove"]): (res["proven_mate"] is not None and res["proven_mate"] <= res["mate_n"]) for res in short_sf_res}

    # Check if any re-search printed a shorter mate that needs Stockfish confirmation
    recheck_shorter_tasks = []
    for cand, recs in short_rechecks.items():
        for rec in recs:
            sc = rec["score"]
            if sc and sc[0] == "mate" and 0 < sc[1] < rec["m"]:
                recheck_shorter_tasks.append({"kind": "recheck_shorter", "cand": cand, "id": rec["id"], "fen": meta[rec["id"]]["fen"], "mate_n": sc[1]})
    recheck_shorter_sf = run_sf_tasks(args.stockfish, recheck_shorter_tasks, workers=args.workers)
    recheck_real_shorter = {(r["cand"], r["id"]) for r in recheck_shorter_sf if r["proven_mate"] is not None and r["proven_mate"] <= r["mate_n"]}

    summary = {
        "total_positions": len(meta),
        "removed_real_shorter_mates": list(removed_shorter.values()),
        "active_positions": len(active_ids),
        "baseline": base_name,
        "baseline_solved": sum(solved[base_name].values()),
        "baseline_false_mates": false_mates[base_name],
        "candidates": {},
    }
    for cand in cands:
        b = sum(1 for pid in active_ids if solved[base_name][pid] and not solved[cand][pid])
        c = sum(1 for pid in active_ids if solved[cand][pid] and not solved[base_name][pid])
        p = exact_mcnemar_onesided(b, c)
        cand_solved = sum(solved[cand].values())
        delta = cand_solved - summary["baseline_solved"]
        short_still_unsolved = []
        for rec in short_rechecks[cand]:
            ok = rec["solution"] or short_alt_proven.get((rec["id"], rec["move"]), False)
            rec["solved_at_10m"] = ok
            sc = rec["score"]
            if sc and sc[0] == "mate":
                if sc[1] <= 0:
                    false_mates[cand].append({"id": rec["id"], "reason": "recheck_wrong_side", "score": sc, "m": rec["m"], "move": rec["move"]})
                elif sc[1] < rec["m"] and (cand, rec["id"]) not in recheck_real_shorter:
                    false_mates[cand].append({"id": rec["id"], "reason": "recheck_shorter_than_shortest", "score": sc, "m": rec["m"], "move": rec["move"]})
            if not ok:
                short_still_unsolved.append(rec)
        gates = {
            "reported_mates_pass": len(false_mates[cand]) == 0,
            "mates_solved_pass": not (delta <= -10 and p < 0.05),
            "short_mates_pass": len(short_still_unsolved) == 0,
        }
        summary["candidates"][cand] = {
            "solved": cand_solved,
            "delta_vs_baseline": delta,
            "discordant_baseline_only_b": b,
            "discordant_candidate_only_c": c,
            "mcnemar_onesided_p": p,
            "false_mates": false_mates[cand],
            "unproven_alts_count": len(unproven_alts[cand]),
            "unproven_alts": unproven_alts[cand],
            "short_mate_rechecks": short_rechecks[cand],
            "short_mates_still_unsolved": short_still_unsolved,
            "gates": gates,
            "all_mate_gates_pass": all(gates.values()),
        }

    pathlib.Path(args.out).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    compact = {
        "active_positions": summary["active_positions"],
        "removed_real_shorter": len(summary["removed_real_shorter_mates"]),
        "baseline_solved": summary["baseline_solved"],
        "baseline_false_mates": len(summary["baseline_false_mates"]),
        "candidates": {
            k: {
                "solved": v["solved"],
                "delta": v["delta_vs_baseline"],
                "b": v["discordant_baseline_only_b"],
                "c": v["discordant_candidate_only_c"],
                "p": round(v["mcnemar_onesided_p"], 6),
                "false_mates": len(v["false_mates"]),
                "short_rechecked": len(v["short_mate_rechecks"]),
                "short_still_unsolved": len(v["short_mates_still_unsolved"]),
                "gates": v["gates"],
            }
            for k, v in summary["candidates"].items()
        },
    }
    print(json.dumps(compact, indent=2))


def cmd_check_endgame(args):
    base = json.load(open(args.empyrean, encoding="utf-8"))
    base_rows = {r["id"]: r for r in base["rows"]}
    base_kept = sum(r["ok"] for r in base_rows.values())
    base_kpk_ok = sum(r["ok"] for r in base_rows.values() if r["cls"] == "KPK")
    base_kpk_n = sum(1 for r in base_rows.values() if r["cls"] == "KPK")
    summary = {
        "positions": len(base_rows),
        "baseline": base["network"],
        "baseline_kept": base_kept,
        "baseline_kpk": f"{base_kpk_ok}/{base_kpk_n}",
        "candidates": {},
    }
    for item in args.candidate:
        name, path = item.split("=", 1)
        data = json.load(open(path, encoding="utf-8"))
        rows = {r["id"]: r for r in data["rows"]}
        assert set(rows) == set(base_rows), f"{name}: position IDs differ from baseline"
        kept = sum(r["ok"] for r in rows.values())
        b = sum(1 for pid in base_rows if base_rows[pid]["ok"] and not rows[pid]["ok"])
        c = sum(1 for pid in base_rows if rows[pid]["ok"] and not base_rows[pid]["ok"])
        p = exact_mcnemar_onesided(b, c)
        delta = kept - base_kept
        kpk_lost = [r for r in rows.values() if r["cls"] == "KPK" and not r["ok"]]
        won_b = sum(1 for pid in base_rows if base_rows[pid]["wdl"] == 1 and base_rows[pid]["ok"] and not rows[pid]["ok"])
        won_c = sum(1 for pid in base_rows if base_rows[pid]["wdl"] == 1 and rows[pid]["ok"] and not base_rows[pid]["ok"])
        draw_b = sum(1 for pid in base_rows if base_rows[pid]["wdl"] == 0 and base_rows[pid]["ok"] and not rows[pid]["ok"])
        draw_c = sum(1 for pid in base_rows if base_rows[pid]["wdl"] == 0 and rows[pid]["ok"] and not base_rows[pid]["ok"])
        gates = {
            "endgame_results_kept_pass": not (delta <= -15 and p < 0.05),
            "kpk_pass": len(kpk_lost) == 0,
        }
        summary["candidates"][name] = {
            "kept": kept,
            "delta_vs_baseline": delta,
            "discordant_baseline_only_b": b,
            "discordant_candidate_only_c": c,
            "won_b": won_b,
            "won_c": won_c,
            "draw_b": draw_b,
            "draw_c": draw_c,
            "mcnemar_onesided_p": p,
            "kpk_kept": f"{sum(r['ok'] for r in rows.values() if r['cls'] == 'KPK')}/{base_kpk_n}",
            "kpk_lost": kpk_lost,
            "gates": gates,
            "all_endgame_gates_pass": all(gates.values()),
        }
    pathlib.Path(args.out).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    pm = sub.add_parser("check-mates")
    pm.add_argument("--mates-json", required=True)
    pm.add_argument("--set", required=True)
    pm.add_argument("--stockfish", required=True)
    pm.add_argument("--jar", required=True)
    pm.add_argument("--baseline", required=True)
    pm.add_argument("--networks", required=True, help="Comma-separated NAME=PATH for re-searching M2/M3 misses")
    pm.add_argument("--workers", type=int, default=6)
    pm.add_argument("--out", required=True)
    pm.set_defaults(func=cmd_check_mates)

    pe = sub.add_parser("check-endgame")
    pe.add_argument("--empyrean", required=True)
    pe.add_argument("--candidate", action="append", required=True, help="NAME=PATH")
    pe.add_argument("--out", required=True)
    pe.set_defaults(func=cmd_check_endgame)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
