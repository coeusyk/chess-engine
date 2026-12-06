#!/usr/bin/env python3
"""King-safety sensitivity replay (Phase 23, Gradient, issue #408).

Replays seven positions from the external losses at a fixed depth while the king-safety scalars are moved up and down by 50
percent, and records what the search does about it. It is a replay, not a tuning run: nothing is promoted, no game is played and
no production value changes. The scalars are applied through the existing --param-overrides file of the pinned v0.7.0 jar.

Stages (each is a separate invocation, and every record is appended to one JSON lines file, so a stopped run resumes):

    python gradient_replay.py apply   ...   no search: shows, from the static evaluation, that every override takes effect
    python gradient_replay.py search  ...   fixed depth searches, MultiPV 1 (leading move) and MultiPV 5 (ranking)
    python gradient_replay.py pairs   ...   Stockfish's move and the game move searched alone, for positions too slow to rank
    python gradient_replay.py report  ...   classification and tables from the records

The decision rule is fixed here, in classify(), before any search is run:

    Sensitive    in at least 3 of the 5 king attack positions the leading move changes to Stockfish's move under the same
                 direction of change, and neither rook endgame control changes its leading move in that direction.
    Insensitive  none of the 7 positions changes its leading move under either direction.
    Mixed        anything else, reported with the positions that moved.

Stockfish's move for each position is the pinned Stockfish 19 depth 24 best move already recorded by the earlier replay
(x1-results.jsonl), so this run starts no reference search. Run from the repository root with tools/external-engines.json present.
Records hold hashes and relative names, never a host path. A search that does not finish inside its cap is marked incomplete and is
not used as depth evidence.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2026-12-06-v070-parameter-quality-assessment-data"))
import x1_probe as probe  # noqa: E402  (reuses the process wrapper, gates, static breakdown and path helpers)

PRODUCTION = {
    "SHIELD_RANK2": 12, "SHIELD_RANK3": 7, "OPEN_FILE_PENALTY": 45, "HALF_OPEN_FILE_PENALTY": 13,
    "OPPOSITE_FLANK_SHIELD_SCALE": 75, "ATK_WEIGHT_KNIGHT": 6, "ATK_WEIGHT_BISHOP": 2, "ATK_WEIGHT_ROOK": 12,
    "ATK_WEIGHT_QUEEN": 0, "KING_SAFETY_SCALE": 100,
}
# The engine clamps this one to 0..100 when it loads the file, so +50 percent cannot be applied in full.
CLAMPED = {"OPPOSITE_FLANK_SHIELD_SCALE": (0, 100)}
NO_CLAMP = (-32768, 32767)
ATTACK = ["lolli-m7", "lolli-m9", "sf4_attack-m11", "sf4_attack-m12", "sf4_attack-m14"]
CONTROL = ["sf4_rook-m40", "sf4_rook-m41"]
POSITIONS = ATTACK + CONTROL
DEPTH = 16
RANKED = 5
OPTIONS = {"EvalType": "Classical", "Hash": 64, "Threads": 1, "OwnBook": "false", "SyzygyOnline": "false"}


def scaled(factor):
    """Every scalar times factor, rounded half up, with the engine's own clamp. A zero stays zero."""
    out = {}
    for key, base in PRODUCTION.items():
        value = int(base * factor + 0.5)
        low, high = CLAMPED.get(key, NO_CLAMP)
        out[key] = max(low, min(high, value))
    return out


SETTINGS = {"baseline": None, "up": scaled(1.5), "down": scaled(0.5)}


# ---------------------------------------------------------------- positions and records

def load_positions(path):
    rows = [line.split("\t") for line in Path(path).read_text().splitlines()]
    head = rows[0]
    table = {r[0]: dict(zip(head, r)) for r in rows[1:]}
    return {pid: table[pid] for pid in POSITIONS}


def stockfish_moves(results_path):
    out = {}
    for line in Path(results_path).read_text().splitlines():
        r = json.loads(line)
        key = r.get("key", "")
        if key.endswith("|sf|depth 24") and key.split("|")[0] in POSITIONS and r.get("final_info", {}).get("depth") == 24:
            out[key.split("|")[0]] = r["bestmove"]
    return out


def done_keys(path):
    if not Path(path).exists():
        return set()
    return {json.loads(line)["key"] for line in Path(path).read_text().splitlines() if line.strip()}


def emit(path, record):
    with open(path, "a") as fh:
        fh.write(json.dumps(record) + "\n")


def write_overrides(directory, name, values):
    path = Path(directory) / f"overrides-{name}.txt"
    path.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
    return path


def start(args, override=None, multipv=None):
    argv = [args.java, "--add-modules", "jdk.incubator.vector", "-jar", probe.winpath(args.vex_jar)]
    if override is not None:
        argv += ["--param-overrides", probe.winpath(override)]
    engine = probe.Uci(argv)
    wanted = dict(OPTIONS)
    if multipv:
        wanted["MultiPV"] = multipv
    engine.handshake(wanted)
    return engine


def check_pin(args):
    config = json.loads(Path(probe.CONFIG).read_text())
    sha = probe.sha256(args.vex_jar)
    if sha != config["vex"]["sha256"]:
        sys.exit(f"jar hash {sha} does not match the pin in {probe.CONFIG}")
    return sha


# ---------------------------------------------------------------- stage 1: application, no search

def static_pass(args, positions, name, values, override_missing=False):
    """Static breakdown of every position in one fresh process started with the given overrides."""
    out = Path(args.out)
    ov = None
    sha = None
    if override_missing:
        ov = Path(args.work_dir) / "overrides-does-not-exist.txt"
    elif values is not None:
        ov = write_overrides(args.work_dir, name, values)
        sha = probe.sha256(ov)
    engine = start(args, ov)
    try:
        table = {pid: probe.eval_breakdown(engine, p["uci_history"], "") for pid, p in positions.items()}
    finally:
        engine.close()
    emit(out, {"key": f"apply|{name}", "kind": "apply", "values": values, "file_sha256": sha,
               "override_file_exists": not override_missing and values is not None, "positions": table})
    return table


def changed(base, other):
    return sorted(pid for pid in base if base[pid] != other[pid])


def stage_apply(args):
    positions = load_positions(args.positions)
    sha = check_pin(args)
    done = done_keys(args.out)
    emit_if = lambda key: key not in done
    plan = [("baseline", None, False), ("identity", dict(PRODUCTION), False),
            ("up", SETTINGS["up"], False), ("down", SETTINGS["down"], False),
            ("typo-key", {"SHIELD_RANK_2": 40}, False), ("missing-file", {"SHIELD_RANK2": 40}, True)]
    # One key at a time at +50 percent, so each key is shown to act. A zero base cannot be scaled, so the queen weight is set to 6.
    for key, base in PRODUCTION.items():
        value = 6 if base == 0 else SETTINGS["up"][key]
        plan.append((f"key-{key}", {key: value}, False))
    tables = {}
    for name, values, missing in plan:
        if emit_if(f"apply|{name}"):
            tables[name] = static_pass(args, positions, name, values, missing)
        else:
            rec = next(json.loads(l) for l in Path(args.out).read_text().splitlines() if json.loads(l)["key"] == f"apply|{name}")
            tables[name] = rec["positions"]
    base = tables["baseline"]
    report = {n: changed(base, t) for n, t in tables.items() if n != "baseline"}
    print("jar sha256", sha)
    for name, moved in report.items():
        print(f"{name:34s} changes the static evaluation of {len(moved)} of {len(base)} positions: {', '.join(moved) or '-'}")
    problems = []
    if report["identity"]:
        problems.append("the production values written as an override file changed the evaluation: the value table is wrong")
    if not report["up"] or not report["down"]:
        problems.append("the up or down override changed no static evaluation: the overrides did not take effect")
    if problems:
        sys.exit("APPLICATION CHECK FAILED: " + "; ".join(problems))
    print("application check passed")


# ---------------------------------------------------------------- stage 2: searches

def search_ranked(engine, history, cap_s, go=None):
    engine.send("ucinewgame")
    engine.send("isready")
    engine.read_until(lambda s: s == "readyok", 60)
    engine.send("position startpos" + (" moves " + history if history else ""))
    engine.send("isready")
    engine.read_until(lambda s: s == "readyok", 60)
    t0 = time.monotonic()
    engine.send(go or f"go depth {DEPTH}")
    lines, best = engine.read_until(lambda s: s.startswith("bestmove"), cap_s)
    capped = best is None
    if capped:
        engine.send("stop")
        more, best = engine.read_until(lambda s: s.startswith("bestmove"), 15)
        lines += more
    wall = time.monotonic() - t0
    infos = [i for i in map(probe.parse_info, lines) if i and "bound" not in i]
    reached = max((i["depth"] for i in infos), default=0)
    latest = {}
    for i in infos:
        if i["depth"] == reached:
            latest[i.get("multipv", 1)] = i
    ranked = [{"rank": k, "move": v["pv"][0] if v.get("pv") else None, "score": v["score"], "kind": v["score_kind"],
               "pv": " ".join(v.get("pv", [])[:8])} for k, v in sorted(latest.items())]
    last = infos[-1] if infos else {}
    return {"completed": (not capped) and reached == DEPTH, "depth_reached": reached, "wall_s": round(wall, 3),
            "nodes": last.get("nodes"), "bestmove": best.split()[1] if best and len(best.split()) > 1 else None, "lines": ranked}


def stage_search(args):
    positions = load_positions(args.positions)
    sha = check_pin(args)
    out = Path(args.out)
    done = done_keys(out)
    started = time.monotonic()
    gate = probe.preflight(30) if not args.skip_preflight else {"skipped": True}
    emit(out, {"key": f"run-start-{int(time.time())}", "kind": "run", "gate": gate, "vex_jar_sha256": sha, "depth": DEPTH,
               "ranked_lines": RANKED, "cap_s": args.cap, "budget_s": args.budget, "settings": SETTINGS})
    print("preflight", gate, flush=True)
    for mpv in (1, RANKED):
        for name, values in SETTINGS.items():
            ov = write_overrides(args.work_dir, name, values) if values else None
            sha_ov = probe.sha256(ov) if ov else None
            for pid in POSITIONS:
                key = f"{pid}|{name}|mpv{mpv}"
                if key in done:
                    continue
                if mpv > 1:
                    # MultiPV 5 costs several times the single line search, so a position whose baseline single line search took
                    # longer than the limit is not ranked this way (the pairs stage covers it with two single move searches).
                    base = next((json.loads(l) for l in out.read_text().splitlines() if f'"key": "{pid}|baseline|mpv1"' in l), None)
                    if base and base["wall_s"] > args.rank_cost_limit:
                        emit(out, {"key": key, "kind": "search_skipped", "position": pid, "setting": name, "multipv": mpv,
                                   "reason": f"baseline single line search took {base['wall_s']} s, above the {args.rank_cost_limit} s limit"})
                        continue
                if probe.cutechess_running():
                    sys.exit("Cute Chess started. Stopping; the records so far are kept and the run resumes from them.")
                if time.monotonic() - started > args.budget:
                    sys.exit(f"time budget of {args.budget} s used. Stopping; the records so far are kept.")
                engine = start(args, ov, mpv if mpv > 1 else None)
                try:
                    rec = search_ranked(engine, positions[pid]["uci_history"], args.cap)
                finally:
                    clean = engine.close()
                rec.update({"key": key, "kind": "search", "position": pid, "setting": name, "multipv": mpv,
                            "override_sha256": sha_ov, "clean_exit": clean})
                emit(out, rec)
                print(f"{key:40s} depth {rec['depth_reached']:2d} {rec['wall_s']:7.1f} s {'' if rec['completed'] else 'INCOMPLETE'} "
                      f"{rec['bestmove']}", flush=True)
        # between the two phases, and after each, confirm the host is still inside the gates
        if not args.skip_preflight:
            mem, cpu = probe.host_memory_and_cpu(2)
            print(f"host check: free {mem} MiB, mean CPU {cpu:.1f}%", flush=True)
            emit(out, {"key": f"host-{int(time.time())}", "kind": "host", "free_mib": mem, "cpu_pct": cpu})
            if mem < 8192:
                sys.exit("host memory below the gate. Stopping.")


def stage_pairs(args):
    """Scores of Stockfish's move and of the game move, each searched alone at the fixed depth, under every setting. This is the
    ranking evidence for the positions whose MultiPV 5 search was too expensive."""
    positions = load_positions(args.positions)
    sha = check_pin(args)
    out = Path(args.out)
    done = done_keys(out)
    sf = stockfish_moves(args.x1_results)
    started = time.monotonic()
    gate = probe.preflight(30) if not args.skip_preflight else {"skipped": True}
    emit(out, {"key": f"pairs-start-{int(time.time())}", "kind": "run", "gate": gate, "vex_jar_sha256": sha, "depth": DEPTH,
               "positions": args.pairs_positions, "cap_s": args.cap, "budget_s": args.budget})
    print("preflight", gate, flush=True)
    for pid in args.pairs_positions:
        for label, move in (("sf", sf[pid]), ("played", positions[pid]["played_uci"])):
            for name, values in SETTINGS.items():
                key = f"{pid}|{name}|only-{label}"
                if key in done:
                    continue
                if probe.cutechess_running():
                    sys.exit("Cute Chess started. Stopping; the records so far are kept and the run resumes from them.")
                if time.monotonic() - started > args.budget:
                    sys.exit(f"time budget of {args.budget} s used. Stopping; the records so far are kept.")
                ov = write_overrides(args.work_dir, name, values) if values else None
                engine = start(args, ov)
                try:
                    rec = search_ranked(engine, positions[pid]["uci_history"], args.cap, go=f"go depth {DEPTH} searchmoves {move}")
                finally:
                    clean = engine.close()
                rec.update({"key": key, "kind": "pair_search", "position": pid, "setting": name, "which": label, "move": move,
                            "override_sha256": probe.sha256(ov) if ov else None, "clean_exit": clean})
                emit(out, rec)
                print(f"{key:40s} depth {rec['depth_reached']:2d} {rec['wall_s']:7.1f} s {'' if rec['completed'] else 'INCOMPLETE'} "
                      f"{move} {rec['lines'][0]['score'] if rec['lines'] else None}", flush=True)


# ---------------------------------------------------------------- stage 3: report

def classify(lead, sf):
    """lead[setting][pid] is the leading move at MultiPV 1. Returns (label, detail)."""
    detail = {}
    for direction in ("up", "down"):
        to_sf = [p for p in ATTACK if lead[direction].get(p) == sf.get(p) and lead["baseline"].get(p) != sf.get(p)]
        control_moved = [p for p in CONTROL if lead[direction].get(p) != lead["baseline"].get(p)]
        detail[direction] = {"attack_to_stockfish_move": to_sf, "controls_moved": control_moved,
                             "sensitive": len(to_sf) >= 3 and not control_moved}
    anything = [p for d in ("up", "down") for p in POSITIONS if lead[d].get(p) != lead["baseline"].get(p)]
    if any(v["sensitive"] for v in detail.values()):
        return "Sensitive", detail
    if not anything:
        return "Insensitive", detail
    return "Mixed", detail


def stage_report(args):
    records = [json.loads(l) for l in Path(args.out).read_text().splitlines() if l.strip()]
    sf = stockfish_moves(args.x1_results)
    positions = load_positions(args.positions)
    search = {r["key"]: r for r in records if r.get("kind") == "search"}
    lead, incomplete = {}, []
    for name in SETTINGS:
        lead[name] = {}
        for pid in POSITIONS:
            r = search.get(f"{pid}|{name}|mpv1")
            if r is None or not r["completed"]:
                incomplete.append(f"{pid}|{name}|mpv1")
            elif r["lines"]:
                lead[name][pid] = r["lines"][0]["move"]
    label, detail = classify(lead, sf)
    if incomplete:
        label = f"{label} (provisional: {len(incomplete)} MultiPV 1 searches missing or incomplete)"
    lines = [f"# King-safety sensitivity replay: results", "", f"Classification: **{label}**", ""]
    lines += ["Settings (king-safety scalars): " + "; ".join(f"{n}: {json.dumps(v)}" for n, v in SETTINGS.items() if v), ""]
    lines += ["| Position | Stockfish 19 move | Baseline | Up | Down |", "|---|---|---|---|---|"]
    for pid in POSITIONS:
        lines.append(f"| {pid} | {sf.get(pid)} | " + " | ".join(str(lead[n].get(pid)) for n in SETTINGS) + " |")
    lines += ["", "Ranking at depth 16, MultiPV 5. Score and rank are for the leading move, Stockfish's move and the move played in the game; "
              "'-' means outside the top 5 or not completed.", "",
              "| Position | Setting | Top moves (score cp) | Rank / score of SF move | Rank / score of game move | Nodes (MPV 1) |", "|---|---|---|---|---|---|"]
    for pid in POSITIONS:
        for name in SETTINGS:
            r5 = search.get(f"{pid}|{name}|mpv5")
            r1 = search.get(f"{pid}|{name}|mpv1")
            if not r5 or not r5["completed"]:
                skipped = any(r.get("key") == f"{pid}|{name}|mpv5" and r.get("kind") == "search_skipped" for r in records)
                lines.append(f"| {pid} | {name} | {'not run (cost)' if skipped else 'incomplete'} | - | - | - |")
                continue
            by_move = {l["move"]: l for l in r5["lines"]}
            top = ", ".join(f"{l['move']} ({l['score']})" for l in r5["lines"][:3])
            def cell(move):
                l = by_move.get(move)
                return f"{l['rank']} / {l['score']}" if l else "-"
            lines.append(f"| {pid} | {name} | {top} | {cell(sf.get(pid))} | {cell(positions[pid]['played_uci'])} | "
                         f"{r1['nodes'] if r1 else '-'} |")
    pairs = {r["key"]: r for r in records if r.get("kind") == "pair_search"}
    if pairs:
        lines += ["", "Stockfish's move and the game move, each searched alone at depth 16 (cp, Vex's score; a positive difference "
                  "means Vex rates Stockfish's move higher):", "",
                  "| Position | Setting | Stockfish move | Game move | SF move minus game move |", "|---|---|---|---|---|"]
        for pid in sorted({r["position"] for r in pairs.values()}):
            for name in SETTINGS:
                a, b = pairs.get(f"{pid}|{name}|only-sf"), pairs.get(f"{pid}|{name}|only-played")
                def score(r):
                    return r["lines"][0]["score"] if r and r["completed"] and r["lines"] else None
                sa, sb = score(a), score(b)
                lines.append(f"| {pid} | {name} | {sa if sa is not None else 'incomplete'} | {sb if sb is not None else 'incomplete'} | "
                             f"{sa - sb if sa is not None and sb is not None else '-'} |")
    lines += ["", "Rule detail:", "", "```", json.dumps(detail, indent=1), "```"]
    Path(args.report).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["apply", "search", "pairs", "report"])
    ap.add_argument("--positions", required=True, help="x1-positions.tsv")
    ap.add_argument("--x1-results", help="x1-results.jsonl (Stockfish 19 depth 24 moves)")
    ap.add_argument("--out", required=True, help="records file (JSON lines)")
    ap.add_argument("--work-dir", help="folder for the override files; must be readable by the Windows java")
    ap.add_argument("--vex-jar")
    ap.add_argument("--java")
    ap.add_argument("--cap", type=int, default=180, help="seconds per search")
    ap.add_argument("--budget", type=int, default=2700, help="seconds for the whole search stage")
    ap.add_argument("--rank-cost-limit", type=int, default=20,
                    help="skip MultiPV ranking for a position whose baseline single line search took longer than this (s)")
    ap.add_argument("--pairs-positions", nargs="*", default=["lolli-m7", "lolli-m9"])
    ap.add_argument("--skip-preflight", action="store_true")
    ap.add_argument("--report", default="gradient-report.md")
    args = ap.parse_args()
    if args.stage in ("apply", "search", "pairs"):
        if not (args.vex_jar and args.java and args.work_dir):
            sys.exit("--vex-jar, --java and --work-dir are required")
        Path(args.work_dir).mkdir(parents=True, exist_ok=True)
    if args.stage in ("report", "pairs") and not args.x1_results:
        sys.exit("--x1-results is required")
    {"apply": stage_apply, "search": stage_search, "pairs": stage_pairs, "report": stage_report}[args.stage](args)


if __name__ == "__main__":
    main()
