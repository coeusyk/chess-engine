#!/usr/bin/env python3
"""Which evaluator really played? Searches only, no games.

Each Vex side's first move of every game it starts is searched again at its recorded depth, once with Classical and once
with the network, from an empty table, and the printed score is compared with the PGN's. The side's own evaluator must
reproduce at least 90 percent of the scores and the other at most 20 percent.

A replay reproduces a score only under the settings the game was played with. So the replay takes every Vex option, the
engine command and the JVM arguments from the match's own argument manifest (the file external_match.py writes with
--argument-manifest-path) and changes only the evaluator. Before any search, and before any game when the launcher calls
it, preflight() compares the options each replay would send with the match's and refuses on any difference. On
2026-12-19 a check copied into a match folder kept its own Hash 16 while the match played at Hash 64, and failed on that
alone (docs/engineering/investigations/2026-12-19-empyrean-1-informational-match.md).

Usage: evaluator_check.py --manifest ARGS.json --pgn MATCH.pgn [--network FILE] [--limit GAMES] [--preflight-only]
Exit status: 0 pass, 1 fail, 2 refused by the preflight.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

EVALUATOR_KEYS = ("EvalType", "EvalFile", "StrictNnue")
REQUIRED = ("Hash", "Threads")
EVALUATORS = ("classical", "nnue")
Row = Tuple[str, str, int, int]  # side, FEN, centipawns, depth


def engines(manifest: Mapping) -> Dict[str, Dict]:
    """Every -engine block of a Cute Chess argument list: launch tokens and options, with -each options applied."""
    blocks: List[Dict] = []
    each: Dict[str, str] = {}
    current: Optional[Dict] = None
    for token in manifest["Arguments"]:
        if token == "-engine":
            current = {"cmd": None, "args": [], "dir": None, "options": {}}
            blocks.append(current)
        elif token == "-each":
            current = {"cmd": None, "args": [], "dir": None, "options": each}
        elif token.startswith("-"):
            current = None
        elif current is not None and "=" in token:
            key, value = token.split("=", 1)
            if key.startswith("option."):
                current["options"][key[len("option."):]] = value
            elif key == "arg":
                current["args"].append(value)
            elif key in ("cmd", "dir", "name"):
                current[key] = value
    for block in blocks:
        clash = set(block["options"]) & set(each)
        if clash:
            raise ValueError(f"{block.get('name')}: option {sorted(clash)[0]} is set both for the engine and under -each")
        block["options"] = {**block["options"], **each}
    return {block["name"]: block for block in blocks}


def vex_sides(manifest: Mapping) -> Dict[str, Dict[str, str]]:
    """The options of every Vex side: an engine the match gives Vex's EvalType option. Being a Java jar is not enough,
    since chess22k and Carballo are jars too. Both launchers always name the evaluator."""
    return {name: block["options"] for name, block in engines(manifest).items() if "EvalType" in block["options"]}


def replay_options(options: Mapping[str, str], evaluator: str, network: Optional[str] = None) -> Dict[str, str]:
    """The match's options with only the evaluator switched. Without --network the network replay loads the side's own
    EvalFile, or the jar's bundled network when the match named none."""
    replay = {k: v for k, v in options.items() if k not in EVALUATOR_KEYS}
    if evaluator == "nnue":
        network = network or options.get("EvalFile")
        if network:
            replay["EvalFile"] = network
        replay.update(StrictNnue="true", EvalType="NNUE")
    else:
        replay["EvalType"] = "Classical"
    return replay


def disagreements(match: Mapping[str, str], replay: Mapping[str, str]) -> List[str]:
    return [f"{k}: match {v}, replay {replay.get(k, '(not sent)')}" for k, v in match.items()
            if k not in EVALUATOR_KEYS and replay.get(k) != v]


def preflight(manifest: Mapping, network: Optional[str],
              replay: Callable[[Mapping[str, str], str, Optional[str]], Dict[str, str]] = replay_options) -> List[str]:
    """Reasons the check cannot stand for this match. Empty means every replay sends the match's own settings."""
    try:
        sides = vex_sides(manifest)
    except ValueError as error:
        return [str(error)]
    if not sides:
        return ["no Vex side (an engine given Vex's EvalType option) in the manifest"]
    errors = []
    for side, options in sorted(sides.items()):
        errors += [f"{side}: the manifest sets no {k}, so a replay cannot be held to it" for k in REQUIRED if k not in options]
        for evaluator in EVALUATORS:
            errors += [f"{side} {evaluator} replay: {d}" for d in disagreements(options, replay(options, evaluator, network))]
    return errors


def first_moves(pgn: str, sides: set, limit: Optional[int] = None) -> List[Row]:
    """Score and depth of the first move of every game a Vex side starts (the side to move in the opening FEN)."""
    rows = []
    for game in [g for g in re.split(r"(?m)^(?=\[Event\s)", pgn) if g.strip()][:limit]:
        tags = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', game))
        mover = tags["White"] if tags["FEN"].split()[1] == "w" else tags["Black"]
        moves = game.split("\n\n", 1)[1] if "\n\n" in game else ""
        first = re.search(r"\{([+-]?\d+\.\d+)/(\d+) ", moves)
        if mover in sides and first:
            rows.append((mover, tags["FEN"], round(float(first[1]) * 100), int(first[2])))
    return rows


def search(block: Mapping, options: Mapping[str, str], rows: Sequence[Row]) -> List[Optional[int]]:
    """Searches every row with one engine process started exactly as the match started this side."""
    p = subprocess.Popen([block["cmd"], *block["args"]], cwd=block["dir"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, bufsize=1)
    assert p.stdin is not None and p.stdout is not None

    def say(line: str) -> None:
        p.stdin.write(line + "\n")

    def until(prefix: str) -> None:
        for line in p.stdout:
            if line.startswith(prefix):
                return
        raise RuntimeError(f"the engine ended before '{prefix}'")

    say("uci"); until("uciok")
    for name, value in options.items():
        say(f"setoption name {name} value {value}")
    say("isready"); until("readyok")
    scores: List[Optional[int]] = []
    for _, fen, _, depth in rows:
        say("ucinewgame"); say("position fen " + fen); say(f"go depth {depth}")
        score = None
        for line in p.stdout:
            found = re.match(rf"info depth {depth} .*?score cp (-?\d+)", line)
            score = int(found[1]) if found else score
            if line.startswith("bestmove"):
                break
        scores.append(score)
    say("quit")
    p.wait(20)
    return scores


def passes(results: Mapping[str, Mapping[str, int]], own: Mapping[str, str]) -> bool:
    other = {"nnue": "classical", "classical": "nnue"}
    return all(results[s]["searches"] and results[s][e] >= 0.9 * results[s]["searches"]
               and results[s][other[e]] <= 0.2 * results[s]["searches"] for s, e in own.items())


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--manifest", required=True, help="Cute Chess argument manifest of the match (Executable, Arguments).")
    p.add_argument("--pgn", required=True)
    p.add_argument("--network", help="Network for the network replays; default the side's EvalFile or the bundled one.")
    p.add_argument("--limit", type=int, help="Only the first LIMIT games of the PGN.")
    p.add_argument("--preflight-only", action="store_true")
    args = p.parse_args(argv)
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    errors = preflight(manifest, args.network)
    if errors:
        print("evaluator check refused before any search:\n  " + "\n  ".join(errors))
        return 2
    sides = vex_sides(manifest)
    print("preflight: every replay sends the match's options except the evaluator (" + ", ".join(sorted(sides)) + ")")
    if args.preflight_only:
        return 0
    blocks = engines(manifest)
    rows = first_moves(Path(args.pgn).read_text(encoding="utf-8", errors="replace"), set(sides), args.limit)
    results = {s: {"searches": sum(r[0] == s for r in rows), "classical": 0, "nnue": 0} for s in sorted(sides)}
    for side in sorted(sides):
        mine = [r for r in rows if r[0] == side]
        for evaluator in EVALUATORS:
            scores = search(blocks[side], replay_options(sides[side], evaluator, args.network), mine)
            results[side][evaluator] = sum(s == r[2] for s, r in zip(scores, mine))
    own = {s: "nnue" if o.get("EvalType", "Classical").casefold() == "nnue" else "classical" for s, o in sides.items()}
    ok = passes(results, own)
    print(json.dumps({"own": own, "results": results}, indent=1))
    print("evaluator check:", "PASS" if ok else "FAIL", "(own evaluator at least 90 percent, the other at most 20 percent)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
