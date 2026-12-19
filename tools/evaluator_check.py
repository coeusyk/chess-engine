#!/usr/bin/env python3
"""Which evaluator really played? Searches only, no games.

Each Vex side's first move of every game it starts is searched again at its recorded depth, once with Classical and once
with the network, from an empty table, and the printed score is compared with the PGN's. The side's own evaluator must
reproduce at least 90 percent of the scores and the other at most 20 percent. A game whose first move carries no usable
score (a book move, a missing depth) cannot be replayed, is reported as unverifiable and stays in the denominator.

A replay reproduces a score only under the settings the game was played with. So the replay takes every Vex option, the
engine command, the JVM arguments and the working directory from the match's own argument manifest (the file
external_match.py writes with --argument-manifest-path) and changes only the evaluator. JVM option variables
(JAVA_TOOL_OPTIONS and the like) are removed from the replay's environment. Before any search, and before any game when
the launcher calls it, preflight() compares the options each replay would send with the match's in both directions
(names ignoring case), requires an explicit command and working directory for every Vex side, and starts every arm once
(uci, isready) so that an arm that cannot start refuses the run. On 2026-12-19 a check copied into a match folder kept its
own Hash 16 while the match played at Hash 64, and failed on that alone
(docs/engineering/investigations/2026-12-19-empyrean-1-informational-match.md).

Scores compare as ("cp", centipawns) or ("mate", N). The replay reads UCI "score mate N" and the PGN's "+MN" or "-MN" with the
same sign and the same N; this convention has not been checked against Cute Chess's source.

Usage: evaluator_check.py --manifest ARGS.json --pgn MATCH.pgn [--network FILE] [--limit GAMES] [--preflight-only]
Exit status: 0 pass, 1 fail, 2 refused by the preflight.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

REQUIRED = ("Hash", "Threads")
EVALUATORS = ("classical", "nnue")
JVM_ENV = ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS")
PROBE_TIMEOUT = 60  # seconds an arm gets to answer readyok; a JVM that loads a network needs several
INITIAL_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
Score = Tuple[str, int]  # ("cp", centipawns) or ("mate", moves, negative when the side to move is mated)
Row = Tuple[str, str, Optional[Score], Optional[int]]  # side, FEN, score, depth (None when the PGN gives none)


def _key(name: str) -> str:
    """UCI option names are the same option whatever their case or spacing."""
    return " ".join(name.split()).casefold()


EVALUATOR_KEYS = {_key(k) for k in ("EvalType", "EvalFile", "StrictNnue")}


def _get(options: Mapping[str, str], name: str) -> Optional[str]:
    return next((v for k, v in options.items() if _key(k) == _key(name)), None)


def _new_block() -> Dict:
    return {"cmd": None, "args": [], "dir": None, "name": None, "options": {}}


def engines(manifest: Mapping) -> Dict[str, Dict]:
    """Every -engine block of a Cute Chess argument list: launch settings (cmd, arg, dir) and options, with the settings
    given under -each applied. A setting given both for an engine and under -each is refused, not guessed at."""
    blocks: List[Dict] = []
    each = _new_block()
    current: Optional[Dict] = None
    for token in manifest["Arguments"]:
        if token == "-engine":
            current = _new_block()
            blocks.append(current)
        elif token == "-each":
            current = each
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
    result: Dict[str, Dict] = {}
    for block in blocks:
        label = block["name"]
        if not label:
            raise ValueError("an engine in the manifest has no name=")
        if label in result:
            raise ValueError(f"engine name {label} is used twice")
        for key in ("cmd", "dir", "args"):
            if block[key] and each[key]:
                raise ValueError(f"{label}: {key.replace('args', 'arg')} is set both for the engine and under -each")
            block[key] = block[key] or each[key]
        own = {_key(k) for k in block["options"]}
        clash = [k for k in each["options"] if _key(k) in own]
        if clash:
            raise ValueError(f"{label}: option {clash[0]} is set both for the engine and under -each")
        merged = {**block["options"], **each["options"]}
        if len({_key(k) for k in merged}) != len(merged):
            raise ValueError(f"{label}: an option is set twice under names that differ only in case")
        block["options"] = merged
        result[label] = block
    return result


def vex_sides(manifest: Mapping) -> Dict[str, Dict[str, str]]:
    """The options of every Vex side: an engine the match gives Vex's EvalType option, however its name is spelled. Being a
    Java jar is not enough, since chess22k and Carballo are jars too. Both launchers always name the evaluator."""
    return {name: block["options"] for name, block in engines(manifest).items() if _get(block["options"], "EvalType") is not None}


def own_evaluator(options: Mapping[str, str]) -> str:
    return "nnue" if (_get(options, "EvalType") or "Classical").casefold() == "nnue" else "classical"


def replay_options(options: Mapping[str, str], evaluator: str, network: Optional[str] = None) -> Dict[str, str]:
    """The options a replay sends. For the side's own evaluator these are the match's own, with --network replacing the
    EvalFile of the network arm (so that preflight can see a network that differs). For the other evaluator only the
    evaluator options change; without --network its network replay loads the side's own EvalFile, or the jar's bundled one."""
    if own_evaluator(options) == evaluator:
        replay = dict(options)
        if network and evaluator == "nnue":
            replay = {k: v for k, v in replay.items() if _key(k) != "evalfile"}
            replay["EvalFile"] = network
        return replay
    replay = {k: v for k, v in options.items() if _key(k) not in EVALUATOR_KEYS}
    if evaluator == "nnue":
        network = network or _get(options, "EvalFile")
        if network:
            replay["EvalFile"] = network
        replay.update(StrictNnue="true", EvalType="NNUE")
    else:
        replay["EvalType"] = "Classical"
    return replay


def disagreements(match: Mapping[str, str], replay: Mapping[str, str], exempt=frozenset({"evaltype"})) -> List[str]:
    """Options the two sides do not agree on, in both directions: set on one side only, or set differently. Names compare
    ignoring case. The exempt names are the evaluator selection the check varies on purpose."""
    m = {_key(k): (k, v) for k, v in match.items()}
    r = {_key(k): (k, v) for k, v in replay.items()}
    out = []
    for key in [*m, *(k for k in r if k not in m)]:
        want, got = m.get(key), r.get(key)
        if key in exempt or (want and got and want[1] == got[1]):
            continue
        out.append(f"{(want or got)[0]}: match {want[1] if want else '(not set)'}, replay {got[1] if got else '(not sent)'}")
    return out


def clean_env() -> Dict[str, str]:
    """The caller's environment without the JVM option variables, which would change the engines the way no manifest says."""
    return {k: v for k, v in os.environ.items() if k.upper() not in JVM_ENV}


def launch(block: Mapping) -> "subprocess.Popen[str]":
    """The engine started exactly as the match started this side: its command, arguments and working directory."""
    return subprocess.Popen([block["cmd"], *block["args"]], cwd=block["dir"], env=clean_env(), stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)


def probe(block: Mapping, options: Mapping[str, str], timeout: float = PROBE_TIMEOUT) -> Optional[str]:
    """None if the arm starts and answers readyok (uci, its options, isready), else the reason it does not."""
    script = "uci\n" + "".join(f"setoption name {n} value {v}\n" for n, v in options.items()) + "isready\nquit\n"
    try:
        p = launch(block)
    except OSError as error:
        return f"cannot start: {error}"
    try:
        out, _ = p.communicate(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return f"no readyok within {timeout} s"
    if any(line.strip() == "readyok" for line in out.splitlines()):
        return None
    return f"the engine exited with code {p.returncode} without answering readyok"


def launch_errors(side: str, block: Mapping) -> List[str]:
    errors = []
    if not block["cmd"]:
        errors.append(f"{side}: the manifest names no command (cmd=), so the replay could not start the engine the match did")
    if not block["dir"]:
        errors.append(f"{side}: the manifest names no working directory (dir=), so the replay would start in the caller's directory")
    elif not (PurePosixPath(block["dir"]).is_absolute() or PureWindowsPath(block["dir"]).is_absolute()):
        errors.append(f"{side}: the working directory {block['dir']} is not an absolute path, "
                      "so it would resolve against the caller's directory")
    return errors


def preflight(manifest: Mapping, network: Optional[str],
              replay: Callable[[Mapping[str, str], str, Optional[str]], Dict[str, str]] = replay_options,
              probe: Callable[[Mapping, Mapping[str, str]], Optional[str]] = probe) -> List[str]:
    """Reasons the check cannot stand for this match. Empty means every replay starts the match's own engine with the
    match's own settings, and every arm the check needs starts."""
    try:
        blocks = engines(manifest)
        sides = vex_sides(manifest)
    except ValueError as error:
        return [str(error)]
    if not sides:
        return ["no Vex side (an engine given Vex's EvalType option) in the manifest"]
    errors = []
    arms = []
    for side, options in sorted(sides.items()):
        errors += launch_errors(side, blocks[side])
        errors += [f"{side}: the manifest sets no {k}, so a replay cannot be held to it" for k in REQUIRED if _get(options, k) is None]
        for evaluator in EVALUATORS:
            sent = replay(options, evaluator, network)
            exempt = {"evaltype"} if evaluator == own_evaluator(options) else {"evaltype"} | EVALUATOR_KEYS
            errors += [f"{side} {evaluator} replay: {d}" for d in disagreements(options, sent, exempt)]
            arms.append((side, evaluator, sent))
    if errors:  # no engine is started for a manifest that is already refused
        return errors
    for side, evaluator, sent in arms:
        reason = probe(blocks[side], sent)
        if reason:
            errors.append(f"{side} {evaluator} replay: {reason}")
    return errors


SCORE = re.compile(r"([+-]?)(?:(\d+\.\d+)|M(\d+))(?:/(\d+))?")
FIRST_MOVE = re.compile(r"\s*(?:\d+\.+\s*)?([^\s{}]+)\s*(?:\{([^}]*)\})?")
RESULTS = ("1-0", "0-1", "1/2-1/2", "*")


def parse_comment(comment: str) -> Tuple[Optional[Score], Optional[int]]:
    """Score and depth of a Cute Chess move comment such as '+0.25/12 0.5s' or '-M3/7 0.1s'. Not a score: (None, None)."""
    words = comment.split()
    found = SCORE.fullmatch(words[0]) if words else None
    if not found:
        return None, None
    sign = -1 if found[1] == "-" else 1
    score: Score = ("mate", sign * int(found[3])) if found[3] else ("cp", sign * round(float(found[2]) * 100))
    return score, int(found[4]) if found[4] else None


def first_moves(pgn: str, sides: set, limit: Optional[int] = None) -> List[Row]:
    """The first move of every game a Vex side starts (the side to move in the opening FEN, the initial position when the
    game has none): its score and depth from the comment on that very move. A move without a usable score is a row too."""
    rows: List[Row] = []
    for game in [g for g in re.split(r"(?m)^(?=\[Event\s)", pgn) if g.strip()][:limit]:
        tags = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', game))
        fen = tags.get("FEN", INITIAL_FEN)
        fields = fen.split()
        if len(fields) < 2 or fields[1] not in ("w", "b"):
            raise ValueError(f"the FEN '{fen}' of a game has no side to move")
        mover = tags.get("White") if fields[1] == "w" else tags.get("Black")
        if mover not in sides:
            continue
        move = FIRST_MOVE.match(re.sub(r"(?m)^\[.*\]\s*$", "", game).strip())
        score, depth = parse_comment(move[2] or "") if move and move[1] not in RESULTS else (None, None)
        rows.append((str(mover), fen, score, depth))
    return rows


def parse_info(line: str) -> Optional[Tuple[int, int, Score]]:
    """(depth, multipv, score) of a UCI info line that carries a score; multipv is 1 when the line has none."""
    words = line.split()
    if words[:1] != ["info"] or words[1:2] == ["string"] or "depth" not in words or "score" not in words:
        return None
    i = words.index("score")
    if words[i + 1:i + 2] not in (["cp"], ["mate"]) or len(words) < i + 3:
        return None
    pv = int(words[words.index("multipv") + 1]) if "multipv" in words else 1
    return int(words[words.index("depth") + 1]), pv, (words[i + 1], int(words[i + 2]))


def search(block: Mapping, options: Mapping[str, str], rows: Sequence[Row]) -> List[Optional[Score]]:
    """Searches every row with one engine process started exactly as the match started this side. The score is the last
    one printed at the row's depth by the principal variation (multipv 1, or a line without multipv)."""
    p = launch(block)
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
    scores: List[Optional[Score]] = []
    for _, fen, _, depth in rows:
        say("ucinewgame"); say("position fen " + fen); say(f"go depth {depth}")
        score = None
        for line in p.stdout:
            found = parse_info(line)
            score = found[2] if found and found[0] == depth and found[1] == 1 else score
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
    results: Dict[str, Dict[str, int]] = {}
    for side in sorted(sides):
        mine = [r for r in rows if r[0] == side]
        usable = [r for r in mine if r[2] is not None and r[3] is not None]
        results[side] = {"searches": len(mine), "unverifiable": len(mine) - len(usable), "classical": 0, "nnue": 0}
        for evaluator in EVALUATORS if usable else ():
            scores = search(blocks[side], replay_options(sides[side], evaluator, args.network), usable)
            results[side][evaluator] = sum(s == r[2] for s, r in zip(scores, usable))
    own = {s: own_evaluator(o) for s, o in sides.items()}
    ok = passes(results, own)
    print(json.dumps({"own": own, "results": results}, indent=1))
    print("evaluator check:", "PASS" if ok else "FAIL", "(own evaluator at least 90 percent, the other at most 20 percent)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
