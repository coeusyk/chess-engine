#!/usr/bin/env python3
"""Which evaluator really played? Searches only, no games.

Each Vex side's first move of every game it starts is searched again at its recorded depth, once with Classical and once
with the network, from an empty table, and the printed score is compared with the PGN's. The side's own evaluator must
reproduce at least 90 percent of the scores and the other at most 20 percent. A game whose first move carries no usable
score (a book move, a missing depth) cannot be replayed, is reported as unverifiable and stays in the denominator.
The one exception is a Classical side on a jar that has no usable network: its network arm cannot start (the engine exits
without readyok), so it is reported as unavailable with the reason, its network searches are skipped, and the side passes
when its own evaluator reproduces at least 90 percent of the scores. Every other side keeps the 90 and 20 percent rule.

A replay reproduces a score only under the settings the game was played with. So the replay takes every Vex option, the
engine command, the JVM arguments and the working directory from the match's own argument manifest (the file
external_match.py writes with --argument-manifest-path) and changes only the evaluator. JVM option variables
(JAVA_TOOL_OPTIONS and the like) are removed from the replay's environment. Before any search, and before any game when
the launcher calls it, preflight() compares the options each replay would send with the match's in both directions
(names ignoring case), requires an explicit command and working directory for every Vex side, and starts every arm once
(uci, isready) so that an arm that cannot start refuses the run. Two arms are treated differently. The own arm of an NNUE
side must load the network the caller pins: the pin is the SHA-256 given as network_sha256 (--network-sha256, 64 hex
digits, either case), compared with the hash the engine prints on the line "info string NNUE network sha256 <hex>" (a
trailing " (bundled)" is ignored). A missing pin, a malformed pin, a missing line or another hash refuses the run, and so
does an arm that ends before readyok, which is what an absent network (or a bundled one that fails its own check) does. A
named EvalFile that is altered but still loads does not end the engine; only the digest comparison catches it. The digest
is read only from lines before readyok. The network arm of a Classical side is the only arm that may fail to start, and
only by the engine ending on its own without readyok and with a non-zero exit status (Vex's fail-closed exit is 2; the
status 0 of an engine that merely obeyed the probe's quit does not count); that is recorded, not refused, and the
--preflight-only output prints the reason. A timeout or a command that cannot start still refuses the run. An EvalType
other than Classical or NNUE (blank padding and case ignored, as Vex does) refuses the run. On 2026-12-19 a check copied into a match folder kept its
own Hash 16 while the match played at Hash 64, and failed on that alone
(docs/engineering/investigations/2026-12-19-empyrean-1-informational-match.md).

Scores compare as ("cp", centipawns) or ("mate", N). The replay reads UCI "score mate N" and the PGN's "+MN" or "-MN" with the
same sign and the same N; this convention has not been checked against Cute Chess's source.

Usage: evaluator_check.py --manifest ARGS.json --pgn MATCH.pgn [--network FILE] [--network-sha256 HEX|SIDE=HEX ...]
       [--limit GAMES] [--preflight-only]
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
from typing import Callable, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple, Union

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
    """The evaluator Vex selects: it trims EvalType and compares it ignoring case, so this does too."""
    return "nnue" if (_get(options, "EvalType") or "Classical").strip().casefold() == "nnue" else "classical"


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


class Probed(NamedTuple):
    reason: Optional[str]  # None when the arm answered readyok, else why it did not
    sha256: Optional[str]  # the network hash the engine printed ("info string NNUE network sha256 <hex>"), if any
    exited: bool = False  # the process ended on its own without readyok and with a non-zero status (Vex's fail-closed exit is 2); false for a timeout, a failed start, or an exit through the quit the probe sends (status 0)


NETWORK_LINE = re.compile(r"info string NNUE network sha256 ([0-9a-f]{64})(?: \(bundled\))?")


def probe(block: Mapping, options: Mapping[str, str], timeout: float = PROBE_TIMEOUT) -> Probed:
    """Starts the arm (uci, its options, isready) and returns whether it answered readyok and which network hash it reported."""
    script = "uci\n" + "".join(f"setoption name {n} value {v}\n" for n, v in options.items()) + "isready\nquit\n"
    try:
        p = launch(block)
    except OSError as error:
        return Probed(f"cannot start: {error}", None)
    try:
        out, _ = p.communicate(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return Probed(f"no readyok within {timeout} s", None)
    lines = [line.strip() for line in out.splitlines()]
    answered = "readyok" in lines
    hashes = [m[1] for m in map(NETWORK_LINE.fullmatch, lines[:lines.index("readyok")] if answered else lines) if m]  # loading ends before readyok
    sha = hashes[-1] if hashes else None
    if answered:
        return Probed(None, sha)
    return Probed(f"the engine exited with code {p.returncode} without answering readyok", sha, p.returncode != 0)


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


def _parse_network_pins(values: Optional[Sequence[str]]) -> Tuple[Optional[Union[str, Dict[str, str]]], List[str]]:
    if not values:
        return None, []
    if len(values) == 1 and "=" not in values[0]:
        return values[0], []
    pins: Dict[str, str] = {}
    errors: List[str] = []
    for item in values:
        if "=" not in item:
            errors.append(f"network_sha256 {item!r} must use SIDE=HEX when specifying multiple pins")
            continue
        side, digest = item.split("=", 1)
        side = side.strip()
        if not side:
            errors.append(f"network_sha256 {item!r} has an empty side name (expected SIDE=HEX)")
            continue
        if side in pins:
            errors.append(f"network_sha256 specifies side {side} more than once")
            continue
        pins[side] = digest
    return pins, errors


def preflight(manifest: Mapping, network: Optional[str],
              replay: Callable[[Mapping[str, str], str, Optional[str]], Dict[str, str]] = replay_options,
              probe: Callable[[Mapping, Mapping[str, str]], Probed] = probe,
              network_sha256: Optional[Union[str, Mapping[str, str]]] = None,
              found: Optional[Dict[str, Dict[str, str]]] = None) -> List[str]:
    """Reasons the check cannot stand for this match. Empty means every replay starts the match's own engine with the
    match's own settings, every NNUE side loads the network network_sha256 names, and every arm the check needs starts.
    The only arm allowed not to start is the network arm of a Classical side, and only when its engine ended on its own.
    When two sides play NNUE, network_sha256 must map each side to its distinct SHA-256 and each side's contrast arm is
    the other side's EvalFile (reported under "opponent"). When found is given it receives "contrast_unavailable"
    (side -> why its network arm did not start) and "network_sha256" (side -> hash its NNUE own arm reported)."""
    try:
        blocks = engines(manifest)
        sides = vex_sides(manifest)
    except ValueError as error:
        return [str(error)]
    if not sides:
        return ["no Vex side (an engine given Vex's EvalType option) in the manifest"]
    if found is None:
        found = {}
    found.update(contrast_unavailable={}, network_sha256={})
    errors = []
    nnue_sides = sorted(s for s, o in sides.items() if own_evaluator(o) == "nnue")
    two_nnue = len(nnue_sides) == 2
    if len(nnue_sides) > 2:
        errors.append("more than two NNUE sides in the manifest are not supported")
    pins: Dict[str, str] = {}
    if isinstance(network_sha256, Mapping):
        for side, digest in network_sha256.items():
            if side not in nnue_sides:
                errors.append(f"network_sha256 names {side}, which is not an NNUE side in the manifest")
            elif not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                errors.append(f"network_sha256[{side!r}] {digest!r} is not 64 hexadecimal digits")
            else:
                pins[side] = digest.lower()
        for side in nnue_sides:
            if side not in network_sha256:
                hint = "SIDE=HEX" if two_nnue else "network_sha256, --network-sha256"
                errors.append(f"{side}: plays the network but no network SHA-256 was given ({hint}), "
                              "so the network it loads cannot be identified")
    elif network_sha256 is not None:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", network_sha256):
            errors.append(f"network_sha256 {network_sha256!r} is not 64 hexadecimal digits")
        elif two_nnue:
            eval_files = [_get(sides[s], "EvalFile") for s in nnue_sides]
            if all(eval_files) and eval_files[0] != eval_files[1]:
                errors.append("two NNUE sides load different networks; supply per-side pins as SIDE=HEX "
                              "(for example --network-sha256 NEW=<hex> --network-sha256 OLD=<hex>)")
        else:
            pins = {s: network_sha256.lower() for s in nnue_sides}
    elif nnue_sides:
        for side in nnue_sides:
            hint = "SIDE=HEX" if two_nnue else "network_sha256, --network-sha256"
            errors.append(f"{side}: plays the network but no network SHA-256 was given ({hint}), "
                          "so the network it loads cannot be identified")
    if two_nnue:
        if network is not None:
            errors.append("--network cannot be used when both sides play NNUE")
        if all(s in pins for s in nnue_sides) and pins[nnue_sides[0]] == pins[nnue_sides[1]]:
            errors.append("both NNUE sides have the same pinned network SHA-256; nothing can be contrasted")
        eval_files = {s: _get(sides[s], "EvalFile") for s in nnue_sides}
        for side in nnue_sides:
            if not eval_files[side]:
                errors.append(f"{side}: two NNUE sides require an explicit EvalFile to build the opponent contrast arm")
        if all(eval_files.values()) and eval_files[nnue_sides[0]] == eval_files[nnue_sides[1]]:
            errors.append("two NNUE sides load the same EvalFile; nothing can be contrasted")
    arms = []
    for side, options in sorted(sides.items()):
        errors += launch_errors(side, blocks[side])
        evaltype = _get(options, "EvalType") or ""
        if evaltype.strip().casefold() not in EVALUATORS:
            errors.append(f"{side}: EvalType {evaltype!r} is neither Classical nor NNUE")
        errors += [f"{side}: the manifest sets no {k}, so a replay cannot be held to it" for k in REQUIRED if _get(options, k) is None]
        if two_nnue and own_evaluator(options) == "nnue":
            other = nnue_sides[1] if side == nnue_sides[0] else nnue_sides[0]
            own_sent = replay(options, "nnue", network)
            errors += [f"{side} nnue replay: {d}" for d in disagreements(options, own_sent, {"evaltype"})]
            arms.append((side, "nnue", own_sent, pins.get(side)))
            opp_file = _get(sides[other], "EvalFile")
            if opp_file:
                opp_sent = replay(options, "nnue", opp_file)
                errors += [f"{side} opponent replay: {d}" for d in disagreements(options, opp_sent, {"evaltype", "evalfile"})]
                arms.append((side, "opponent", opp_sent, pins.get(other)))
        else:
            for evaluator in EVALUATORS:
                sent = replay(options, evaluator, network)
                exempt = {"evaltype"} if evaluator == own_evaluator(options) else {"evaltype"} | EVALUATOR_KEYS
                errors += [f"{side} {evaluator} replay: {d}" for d in disagreements(options, sent, exempt)]
                expected_pin = pins.get(side) if evaluator == "nnue" and evaluator == own_evaluator(options) else None
                arms.append((side, evaluator, sent, expected_pin))
    if errors:  # no engine is started for a manifest that is already refused
        return errors
    for side, evaluator, sent, expected_pin in arms:
        got = probe(blocks[side], sent)
        own = evaluator == own_evaluator(sides[side])
        if got.reason and got.exited and evaluator == "nnue" and not own:
            found["contrast_unavailable"][side] = got.reason  # a jar without a usable network, checked on its own evaluator alone
        elif got.reason:
            errors.append(f"{side} {evaluator} replay: {got.reason}")
        elif expected_pin is not None:
            if got.sha256 is None:
                errors.append(f"{side} {evaluator} replay: the engine reported no network identity (no 'info string NNUE network sha256' line)")
            elif got.sha256 != expected_pin:
                errors.append(f"{side} {evaluator} replay: the engine loaded network {got.sha256}, the pinned network is {expected_pin}")
            elif own:
                found["network_sha256"][side] = got.sha256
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
    """A Classical side whose results carry "contrast_unavailable" passes on its own evaluator alone."""
    other = {"nnue": "classical", "classical": "nnue"}
    two_nnue = sum(e == "nnue" for e in own.values()) == 2
    for s, e in own.items():
        row = results[s]
        contrast = "opponent" if (two_nnue and e == "nnue") or "opponent" in row else other[e]
        if not row["searches"] or row[e] < 0.9 * row["searches"]:
            return False
        if not (e == "classical" and row.get("contrast_unavailable")) and row[contrast] > 0.2 * row["searches"]:
            return False
    return True


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--manifest", required=True, help="Cute Chess argument manifest of the match (Executable, Arguments).")
    p.add_argument("--pgn", required=True)
    p.add_argument("--network", help="Network for the network replays; default the side's EvalFile or the bundled one.")
    p.add_argument("--network-sha256", action="append", metavar="HEX|SIDE=HEX",
                   help="SHA-256 of the network the NNUE side(s) must load. Repeatable as SIDE=HEX when both sides play NNUE.")
    p.add_argument("--limit", type=int, help="Only the first LIMIT games of the PGN.")
    p.add_argument("--preflight-only", action="store_true")
    args = p.parse_args(argv)
    pins, pin_errors = _parse_network_pins(args.network_sha256)
    if pin_errors:
        print("evaluator check refused before any search:\n  " + "\n  ".join(pin_errors))
        return 2
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    found: Dict[str, Dict[str, str]] = {}
    errors = preflight(manifest, args.network, network_sha256=pins, found=found)
    if errors:
        print("evaluator check refused before any search:\n  " + "\n  ".join(errors))
        return 2
    sides = vex_sides(manifest)
    nnue_sides = sorted(s for s, o in sides.items() if own_evaluator(o) == "nnue")
    two_nnue = len(nnue_sides) == 2
    print("preflight: every replay sends the match's options except the evaluator (" + ", ".join(sorted(sides)) + ")")
    for side, sha in sorted(found["network_sha256"].items()):
        print(f"preflight: {side} loaded network {sha}")
    for side, reason in sorted(found["contrast_unavailable"].items()):
        print(f"preflight: {side} network arm unavailable: {reason}")
    if args.preflight_only:
        return 0
    blocks = engines(manifest)
    rows = first_moves(Path(args.pgn).read_text(encoding="utf-8", errors="replace"), set(sides), args.limit)
    results: Dict[str, Dict] = {}
    for side in sorted(sides):
        mine = [r for r in rows if r[0] == side]
        usable = [r for r in mine if r[2] is not None and r[3] is not None]
        if two_nnue and own_evaluator(sides[side]) == "nnue":
            other = nnue_sides[1] if side == nnue_sides[0] else nnue_sides[0]
            results[side] = {"searches": len(mine), "unverifiable": len(mine) - len(usable), "nnue": 0, "opponent": 0}
            if usable:
                own_scores = search(blocks[side], replay_options(sides[side], "nnue", None), usable)
                results[side]["nnue"] = sum(s == r[2] for s, r in zip(own_scores, usable))
                opp_scores = search(blocks[side], replay_options(sides[side], "nnue", _get(sides[other], "EvalFile")), usable)
                results[side]["opponent"] = sum(s == r[2] for s, r in zip(opp_scores, usable))
            continue
        results[side] = {"searches": len(mine), "unverifiable": len(mine) - len(usable), "classical": 0, "nnue": 0}
        unavailable = found["contrast_unavailable"].get(side)
        if unavailable:  # only the network arm of a Classical side can be unavailable
            results[side].update(nnue=None, contrast_unavailable=unavailable)
        for evaluator in EVALUATORS if usable else ():
            if unavailable and evaluator == "nnue":
                continue
            scores = search(blocks[side], replay_options(sides[side], evaluator, args.network), usable)
            results[side][evaluator] = sum(s == r[2] for s, r in zip(scores, usable))
    own = {s: own_evaluator(o) for s, o in sides.items()}
    ok = passes(results, own)
    print(json.dumps({"own": own, "results": results}, indent=1))
    print("evaluator check:", "PASS" if ok else "FAIL",
          "(own evaluator at least 90 percent, the other at most 20 percent; a side with an unavailable contrast: own evaluator only)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
