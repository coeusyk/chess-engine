#!/usr/bin/env python3
"""Fixed-depth searches of real game positions in game order, with one engine process per game and its table kept warm.

Why it exists: the depth-13 bench builds a fresh searcher and table per position, so a change that acts through what the
table holds from the previous move (#489: the stale root entry) is invisible there. This replays games the way a match
drives the engine: `ucinewgame` once per game, then `position fen <start> moves ...` with the full history and a fixed
`go depth D` for every searched ply, so each search inherits the table the earlier ones left.

    warm_tt_sequence.py build   --pgn GAMES.pgn --replayer-jar ENGINE.jar --games N --out SEQUENCE.json
    warm_tt_sequence.py run     --sequence SEQUENCE.json --jar ENGINE.jar --depth D --out RESULT.jsonl [--hash-mb 16]
    warm_tt_sequence.py compare BASE.jsonl CANDIDATE.jsonl

`build` takes the first N complete games of the PGN in file order (parsed by Vex's own PgnReplayer) and searches one side
per game, White in even-numbered games and Black in odd ones, as one engine of a match would. `run` is deterministic
(Threads=1, fixed depth), so two builds compared on one sequence differ only by what they search; node counts are the
measure, and wall time is recorded but is a diagnostic only. It runs the engine under the Python that runs this script,
through a small launcher, so it is meant for Linux and qualified WSL2 (relative comparisons of two builds).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
SCHEMA = "warm-tt-sequence/1"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_replay(text: str, games: int) -> List[Dict[str, Any]]:
    """The first `games` games of a PgnReplayer TSV, each as its start FEN and its UCI moves."""
    out: List[Dict[str, Any]] = []
    for line in text.splitlines():
        cols = line.split("\t")
        if cols[0] == "GAME":
            if len(out) == games:
                break
            out.append({"index": int(cols[1]), "start_fen": cols[6], "moves": []})
        elif cols[0] == "PLY" and out and int(cols[1]) == out[-1]["index"]:
            out[-1]["moves"].append(cols[4])
    if len(out) < games:
        raise SystemExit(f"the PGN holds {len(out)} complete games, {games} were asked for")
    return out


def build(pgn: str, replayer_jar: str, games: int, out: str) -> None:
    replay = subprocess.run(["java", "-cp", replayer_jar, "coeusyk.game.chess.core.tools.PgnReplayer", pgn],
                            capture_output=True, text=True, check=True)
    record = {"schema": SCHEMA, "pgn": Path(pgn).name, "pgn_sha256": hashlib.sha256(Path(pgn).read_bytes()).hexdigest(),
              "games": parse_replay(replay.stdout, games)}
    Path(out).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def searched_plies(game_number: int, moves: Sequence[str]) -> List[int]:
    """Plies searched in a game: the side to move at ply 0 in even games, the other side in odd games."""
    return [ply for ply in range(len(moves)) if ply % 2 == game_number % 2]


def run(sequence: str, jar: str, depth: int, out: str, hash_mb: int = 16) -> None:
    driver = _load("uci_driver")
    record = json.loads(Path(sequence).read_text(encoding="utf-8"))
    if record.get("schema") != SCHEMA:
        raise SystemExit("not a warm-tt-sequence file")
    config = driver.StockfishLabelConfig(engine_path=Path(jar), depth=depth, timeout_seconds=600.0)
    with tempfile.TemporaryDirectory() as tmp:
        launcher = Path(tmp) / "engine.py"
        launcher.write_text("import os, sys\n"
                            f"os.execvp('java', ['java', '--add-modules', 'jdk.incubator.vector', '-jar', {os.path.abspath(jar)!r}])\n",
                            encoding="utf-8")
        engine_path = launcher if jar.endswith(".jar") else Path(jar)
        with open(out, "w", encoding="utf-8") as sink:
            for number, game in enumerate(record["games"]):
                with driver.UciEngine(engine_path, options=(("Hash", str(hash_mb)), ("EvalType", "Classical"))) as engine:
                    engine.start()
                    for i, ply in enumerate(searched_plies(number, game["moves"])):
                        started = time.perf_counter()
                        try:
                            result = engine.evaluate(game["start_fen"], config, moves=game["moves"][:ply], new_game=(i == 0))
                        except driver.EngineProtocolError:
                            # With one legal move the engine plays it without searching (UciApplication's
                            # single-legal-move shortcut) and prints no score. The bestmove line was consumed, so
                            # the engine is ready for the next search; the row records the forced move with 0 nodes.
                            sink.write(json.dumps({"game": number, "ply": ply, "nodes": 0, "forced": True}) + "\n")
                            continue
                        sink.write(json.dumps({"game": number, "ply": ply, "nodes": result.search_nodes,
                                               "depth": result.search_depth, "bestmove": result.bestmove,
                                               "score_cp": result.eval_cp, "score_mate": result.eval_mate,
                                               "wall_ms": round((time.perf_counter() - started) * 1000)}) + "\n")


def compare(base: str, candidate: str) -> Dict[str, Any]:
    rows = [[json.loads(line) for line in Path(p).read_text(encoding="utf-8").splitlines() if line] for p in (base, candidate)]
    if [(r["game"], r["ply"]) for r in rows[0]] != [(r["game"], r["ply"]) for r in rows[1]]:
        raise SystemExit("the two results are not of the same sequence")
    ratios = [c["nodes"] / b["nodes"] for b, c in zip(*rows) if b["nodes"]]
    total = [sum(r["nodes"] for r in side) for side in rows]
    return {"searches": len(rows[0]), "base_nodes": total[0], "candidate_nodes": total[1],
            "total_ratio": total[1] / total[0], "median_ratio": statistics.median(ratios),
            # a ratio near 1 is ambiguous on its own: the change never fired, or it fired and broke even
            "searches_with_different_nodes": sum(b["nodes"] != c["nodes"] for b, c in zip(*rows)),
            "same_bestmove": sum(b.get("bestmove") == c.get("bestmove") for b, c in zip(*rows)),
            "forced_moves": [sum(bool(r.get("forced")) for r in side) for side in rows]}


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Fixed-depth searches of game positions with the table kept warm.")
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--pgn", required=True)
    b.add_argument("--replayer-jar", required=True)
    b.add_argument("--games", type=int, required=True)
    b.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--sequence", required=True)
    r.add_argument("--jar", required=True)
    r.add_argument("--depth", type=int, required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--hash-mb", type=int, default=16)
    c = sub.add_parser("compare")
    c.add_argument("base")
    c.add_argument("candidate")
    args = p.parse_args(argv)
    if args.command == "build":
        build(args.pgn, args.replayer_jar, args.games, args.out)
    elif args.command == "run":
        run(args.sequence, args.jar, args.depth, args.out, args.hash_mb)
    else:
        print(json.dumps(compare(args.base, args.candidate), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
