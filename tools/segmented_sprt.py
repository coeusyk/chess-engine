#!/usr/bin/env python3
"""An SPRT played as a fixed sequence of short matches (segments), so that it can be paused and continued (#403).

The book is ordered once into a schedule of opening pairs. Every segment is one `fixed_count_match.py` run over the next
slice of that schedule. A segment is counted only after it has been validated, by one fsynced line in an append-only
ledger, and the ledger is the only state. The LLR is the Cute Chess port of release-sprt-analyze.py on the summed counts.

What may be claimed, and no more (do not say "statistically equivalent" without these limits):
  same counts       the LLR is the function Cute Chess 1.5.1 evaluates (trinomial, Jeffreys +0.5, estimated draw Elo). It
                    matches the printed value to its two decimals on the archived runs
  checking per      simulated only: true Elo 0 and +5, bounds [0, 5], cap 10,000, independent pairs from the #475
  64 games          distribution, 2,000 trials per cell. Wrong decisions were about 0.02 in both cases against a nominal
                    0.05. Other bounds, caps or draw rates are not covered
  pause             at a segment boundary adds no selection, because the segment in flight is finished and counted. This
                    holds while segments are independent and the run is later continued
  abrupt stop       discard and replay is not exactly unbiased. The expected committed total shifts by
                    -Cov(score, duration) / E[duration] per interruption, estimated at 0.004 score points and 0.0002 LLR
                    on the #475 data (length_bias.py)
  quarantine        a quarantined segment is not in the statistic. A replay is valid only when the cause lies outside
                    both engines. If the engines caused it, the run is invalid and is not read
  never continued   not a result: it is reported as INTERRUPTED with its counts and LLR
  host conditions   not modelled. Sessions can differ in load and memory, so counts are reported per session
  test conditions   not identical to one long match. Engine JVMs restart with every segment, so more games start on a
                    cold JIT. This affects both sides, but its effect on a given candidate is not measured. A segmented
                    run is never pooled with an ordinary one

The full text is in docs/engineering/segmented-sprt.md.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import spsa_tune  # noqa: E402
from spsa_tune import ConfigError, RunLog, lock, scrub  # noqa: E402,F401

fcm = spsa_tune.fcm
sprt_linux = fcm.sprt_linux

_spec = importlib.util.spec_from_file_location("release_sprt_analyze", SCRIPT_DIR / "release-sprt-analyze.py")
rsa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rsa)
position_key = rsa.position_key

SCHEMA = "segmented-sprt/1"
LEDGER = "ledger.jsonl"
SALT = b"vex-segmented-sprt-v1\n"
TOOLS = ("sprt_linux.py", "fixed_count_match.py", "nnue_preflight.py", "match_validation.py", "spsa_tune.py", "release-sprt-analyze.py",
         "segmented_sprt.py")
# Fixed at prepare: the manifest keys, which are also the argument names.
SETTINGS = ("seed", "cap_games", "segment_pairs", "elo0", "elo1", "alpha", "beta", "max_time_losses", "tc", "concurrency",
            "hash", "threads", "new_option", "old_option")


# ----------------------------------------------------------------------------------------------------------------
# The schedule
# ----------------------------------------------------------------------------------------------------------------

def segment_games(cap_games: int, segment_pairs: int) -> List[int]:
    """Games of every segment. The last one is shorter when the cap is not a multiple of the segment size."""
    if cap_games <= 0 or cap_games % 2 or segment_pairs <= 0:
        raise ConfigError("the cap must be a positive even number of games and a segment at least one opening pair")
    full, rest = divmod(cap_games, 2 * segment_pairs)
    return [2 * segment_pairs] * full + ([rest] if rest else [])


def build_schedule(book: bytes, seed: int, pairs: int) -> List[str]:
    """The first `pairs` book lines in the order of sha256(salt, seed, line), as release-sprt-openings.py orders them, so
    the order depends neither on a Python version nor on the order of the file."""
    lines = [line.rstrip() for line in book.split(b"\n") if line.strip()]
    try:
        text = {line: line.decode("utf-8") for line in lines}
    except UnicodeDecodeError as error:
        raise ConfigError("the opening book is not text") from error
    if len({position_key(text[line]) for line in lines}) != len(lines):
        raise ConfigError("the opening book has the same position twice")
    if len(lines) < pairs:
        raise ConfigError(f"the opening book has {len(lines)} openings and the cap needs {pairs}")
    salt = SALT + str(seed).encode() + b"\n"
    return [text[line] for line in sorted(lines, key=lambda line: hashlib.sha256(salt + line).digest())[:pairs]]


def slice_for(schedule: Sequence[str], games: Sequence[int], k: int) -> List[str]:
    start = sum(games[:k - 1]) // 2
    return list(schedule[start:start + games[k - 1] // 2])


def epd_bytes(lines: Sequence[str]) -> bytes:
    return "".join(line + "\n" for line in lines).encode("utf-8")


# ----------------------------------------------------------------------------------------------------------------
# The manifest
# ----------------------------------------------------------------------------------------------------------------

def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def java_version_line() -> str:
    """The line naming the version: with JDK_JAVA_OPTIONS set, the first line of `java -version` is only a notice."""
    try:
        done = subprocess.run([sprt_linux.java_command(os.environ), "-version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        raise ConfigError("java cannot be run") from error
    for line in (done.stderr + done.stdout).splitlines():
        if ' version "' in line:
            return line.strip()
    raise ConfigError("java -version printed no version line")


def identity(args: argparse.Namespace) -> Dict[str, Any]:
    """Names and hashes of everything a session plays with. No path."""
    try:
        cutechess = sprt_linux.locate_cutechess(os.environ)
    except sprt_linux.LauncherError as error:
        raise ConfigError(scrub(str(error))) from error
    files: Dict[str, Any] = {}
    for label, path in (("new jar", args.new), ("old jar", args.old), ("openings file", args.openings_file),
                        ("new parameter file", args.new_param_overrides), ("old parameter file", args.old_param_overrides),
                        ("Cute Chess executable", cutechess)):
        if not path:
            files[label] = None
            continue
        if not Path(path).is_file():
            raise ConfigError(f"{label} not found: {Path(path).name}")
        files[label] = {"file": Path(path).name, "sha256": sprt_linux.file_sha256(Path(path))}
    return {"files": files, "java_version_line": java_version_line(),
            "tools": {name: sprt_linux.file_sha256(SCRIPT_DIR / name) for name in TOOLS}}


def normalize(arguments: Sequence[str], games: int) -> List[str]:
    """A Cute Chess argument array with every local path replaced by a placeholder, so that it can be recorded in the
    manifest and compared between segments. The files behind the placeholders are compared by hash."""
    out, previous = [], ""
    for token in arguments:
        value = token
        if token.startswith("cmd="):
            value = "cmd={java}"
        elif previous == "arg=-jar":
            value = "arg={jar}"
        elif previous == "arg=--param-overrides":
            value = "arg={parameters}"
        elif previous == "-pgnout":
            value = "{pgn}"
        elif previous == "-openings" and token.startswith("file="):
            value = "file={openings}"
        elif previous == "-games" and token == str(games):
            value = "{games}"
        out.append(value)
        previous = token
    return out


def engine_options(hash_mb: int, extra: Sequence[str]) -> List[str]:
    return [f"Hash={hash_mb}"] + list(extra)


def check_settings(args: argparse.Namespace) -> None:
    if not (args.elo0 < args.elo1 and 0 < args.alpha < 0.5 and 0 < args.beta < 0.5):
        raise ConfigError("elo0 must be below elo1, and alpha and beta between 0 and 0.5")
    evaluators = [[o for o in options if o.partition("=")[0].strip().casefold() == "evaltype"] for options in (args.new_option, args.old_option)]
    if evaluators != [["EvalType=Classical"], ["EvalType=Classical"]]:  # every campaign is registered, and a network needs an EvalFile, which is a local file
        raise ConfigError("both sides need the option EvalType=Classical: a campaign names its evaluators, and a segmented run does "
                          "not support a network yet")
    if args.seed < 0 or args.max_time_losses < 0 or args.concurrency < 1 or args.hash < 1 or args.threads < 1 or not args.tc:
        raise ConfigError("seed and max-time-losses must not be negative, concurrency, hash and threads must be positive")
    for option in [*args.new_option, *args.old_option]:
        name, separator, _ = option.partition("=")
        if not separator or name.lower() in ("hash", "threads"):
            raise ConfigError(f"an extra engine option is NAME=VALUE, and Hash and Threads have their own flags: {scrub(option)}")
        if sprt_linux.redact_option(option) != option:
            raise ConfigError(f"engine option {name} names a local file, which a segmented run does not support")


WINDOWS_MOUNT = Path("/mnt")


def on_windows_drive(run_dir: Path) -> bool:
    here = run_dir.resolve()
    return os.name != "nt" and sprt_linux.is_wsl() and WINDOWS_MOUNT in (here, *here.parents)


def refuse_windows_drive(run_dir: Path) -> None:
    """Locking and fsync below /mnt under WSL are not verified, so a command that writes the ledger refuses such a folder.
    The native layout runs the Windows Python on a Windows path instead, and `pause` and `summary` are allowed here."""
    if on_windows_drive(run_dir):
        raise ConfigError("under WSL a ledger below /mnt is refused, because locking and fsync there are not verified: run the "
                          "Windows Python on a Windows path, or use a folder on the WSL file system")


def prepare(args: argparse.Namespace, run_dir: Path) -> Dict[str, Any]:
    """Writes schedule.epd, manifest.json and the first ledger record. Nothing is played."""
    refuse_windows_drive(run_dir)
    if any((run_dir / name).exists() for name in ("manifest.json", "schedule.epd", LEDGER, "segments")):
        raise ConfigError("the run folder is already prepared: a run is never overwritten")
    check_settings(args)
    sizes = segment_games(args.cap_games, args.segment_pairs)
    current = identity(args)
    schedule = epd_bytes(build_schedule(Path(args.openings_file).read_bytes(), args.seed, args.cap_games // 2))
    template = fcm.build_arguments("java", "new.jar", "old.jar", args.tc, sizes[0], args.concurrency, args.threads,
                                   engine_options(args.hash, args.new_option), engine_options(args.hash, args.old_option),
                                   "match.pgn", "openings.epd",
                                   "sequential", args.seed, new_param_overrides=args.new_param_overrides or None,
                                   old_param_overrides=args.old_param_overrides or None)
    manifest = {"schema": SCHEMA, **{name: getattr(args, name) for name in SETTINGS}, "segment_games": sizes,
                "schedule_sha256": sha256_of(schedule), **current, "arguments": normalize(template, sizes[0])}
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "schedule.epd").write_bytes(schedule)
    sprt_linux.write_json(run_dir / "manifest.json", manifest)
    RunLog(run_dir / LEDGER).append("run_start", manifest_sha256=sprt_linux.file_sha256(run_dir / "manifest.json"),
                                    schedule_sha256=manifest["schedule_sha256"])
    return manifest


def load_manifest(run_dir: Path) -> Dict[str, Any]:
    try:
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError("the run folder has no readable manifest.json (prepare the run first)") from error
    if manifest.get("schema") != SCHEMA:
        raise ConfigError("manifest.json is not a segmented SPRT manifest")
    return manifest


def run_start(run_dir: Path) -> Dict[str, Any]:
    """The first ledger line alone, readable even when the last line is torn."""
    try:
        with (run_dir / LEDGER).open("rb") as handle:
            record = json.loads(handle.readline())
        if record["event"] != "run_start":
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ConfigError("the ledger has no run_start record") from error
    return record


def check_identity(manifest: Mapping[str, Any], run_dir: Path, args: argparse.Namespace) -> None:
    """Refuses a session that would not play what was prepared, and names every item that changed."""
    current = identity(args)
    changed = [label for label, entry in current["files"].items()
               if (entry or {}).get("sha256") != (manifest["files"].get(label) or {}).get("sha256")]
    changed += [f"tool {name}" for name, sha in current["tools"].items() if manifest["tools"].get(name) != sha]
    if current["java_version_line"] != manifest["java_version_line"]:
        changed.append("Java version")
    changed += [name for name in SETTINGS if getattr(args, name, None) is not None and getattr(args, name) != manifest[name]]
    schedule = run_dir / "schedule.epd"
    start = run_start(run_dir)
    if not schedule.is_file() or sprt_linux.file_sha256(schedule) != manifest["schedule_sha256"] \
            or start["schedule_sha256"] != manifest["schedule_sha256"]:
        changed.append("schedule.epd")
    if sprt_linux.file_sha256(run_dir / "manifest.json") != start["manifest_sha256"]:
        changed.append("manifest.json")
    if changed:
        raise ConfigError("the session differs from the prepared run, so it is refused: " + ", ".join(changed))


# ----------------------------------------------------------------------------------------------------------------
# The ledger
# ----------------------------------------------------------------------------------------------------------------

def repair_tail(path: Path) -> Optional[Path]:
    """Sets aside what follows the last newline (a line torn by a power loss) and truncates the ledger to its complete
    lines. This is the only place that shortens the ledger, and only an uncommitted line can be affected."""
    if not path.is_file():
        return None
    data = path.read_bytes()
    keep = data.rfind(b"\n") + 1
    if keep == len(data):
        return None
    number = 1
    while (torn := path.with_name(f"{path.name}.torn-{number}")).exists():
        number += 1
    with torn.open("xb") as handle:
        handle.write(data[keep:])
        handle.flush()
        os.fsync(handle.fileno())
    with path.open("r+b") as handle:
        handle.truncate(keep)
        os.fsync(handle.fileno())
    return torn


@dataclass
class State:
    committed: List[Dict[str, Any]] = field(default_factory=list)  # segment_end records, in order
    dangling: Optional[Dict[str, Any]] = None  # a segment_start with no outcome
    quarantined: Optional[Dict[str, Any]] = None  # the open quarantine
    ended: Optional[Dict[str, Any]] = None
    attempts: Dict[int, int] = field(default_factory=dict)
    discards: Dict[int, int] = field(default_factory=dict)
    sessions: int = 0

    def total(self, key: str) -> int:
        return sum(record[key] for record in self.committed)

    wins = property(lambda self: self.total("wins"))
    losses = property(lambda self: self.total("losses"))
    draws = property(lambda self: self.total("draws"))
    time_losses = property(lambda self: self.total("time_losses"))
    games = property(lambda self: self.wins + self.losses + self.draws)
    next_k = property(lambda self: len(self.committed) + 1)


def read_state(records: Sequence[Dict[str, Any]]) -> State:
    s = State()

    def refuse(why: str):
        raise ConfigError(f"the ledger cannot be trusted: {why}")

    for number, r in enumerate(records):
        event = r["event"]
        if s.ended is not None:
            refuse(f"{event} follows run_end")
        if (number == 0) != (event == "run_start"):
            refuse("run_start must be the first record and only that one")
        if event == "run_start" or event == "paused":
            continue
        if event == "session_start":
            s.sessions += 1
        elif event == "segment_start":
            if s.dangling or s.quarantined or r["k"] != s.next_k:
                refuse(f"segment_start {r['k']} does not follow the ledger")
            s.dangling = r
            s.attempts[r["k"]] = s.attempts.get(r["k"], 0) + 1
        elif event in ("segment_end", "segment_discarded", "segment_quarantined"):
            if s.dangling is None or (s.dangling["k"], s.dangling["attempt"]) != (r["k"], r["attempt"]):
                refuse(f"{event} {r['k']} has no matching segment_start")
            s.dangling = None
            if event == "segment_end":
                s.committed.append(r)
            elif event == "segment_discarded":
                s.discards[r["k"]] = s.discards.get(r["k"], 0) + 1
            else:
                s.quarantined = r
        elif event == "quarantine_resolved":
            q = s.quarantined
            if q is None or (q["k"], q["attempt"]) != (r["k"], r["attempt"]):
                refuse("quarantine_resolved without that open quarantine")
            if r["resolution"] == "invalid":
                s.quarantined = {**q, "resolution": "invalid"}  # stays open: nothing is ever played after it
            elif r["resolution"] == "replay" and q.get("resolution") != "invalid":
                s.quarantined = None
            else:
                refuse("an invalid run cannot be replayed, and replay and invalid are the only resolutions")
        elif event == "run_end":
            if s.quarantined and r["state"] in ("H1", "H0", "CAP"):
                refuse(f"the run ends in {r['state']} while a quarantine is open")
            s.ended = r
        else:
            refuse(f"unknown event {event}")
    return s


def invalid_resolution(state: State) -> bool:
    """The run is invalid from the moment of the resolution, also when the process died before it wrote run_end."""
    return bool(state.quarantined and state.quarantined.get("resolution") == "invalid") or \
        bool(state.ended and state.ended["state"] == "INVALID")


def decide(wins: int, losses: int, draws: int, manifest: Mapping[str, Any]) -> Tuple[float, Optional[str]]:
    if wins + losses + draws == 0:  # no evidence: the estimator's prior must not show as a small negative LLR
        return 0.0, None
    llr = rsa.cutechess_llr(wins, losses, draws, manifest["elo0"], manifest["elo1"])
    alpha, beta = manifest["alpha"], manifest["beta"]
    if llr >= math.log((1 - beta) / alpha):
        return llr, "H1"
    if llr <= math.log(beta / (1 - alpha)):
        return llr, "H0"
    return llr, "CAP" if wins + losses + draws >= manifest["cap_games"] else None


# ----------------------------------------------------------------------------------------------------------------
# Playing and validating a segment
# ----------------------------------------------------------------------------------------------------------------

SEGMENTS = "segments"
EVIDENCE = ("openings.epd", "match.log", "match.pgn", "provenance.json", "arguments.json")  # hashed when a segment is counted
STATUS_PAUSED, STATUS_HALTED = 2, 3
_RESULT_TEXT = re.compile(r"^Finished game \d+ \(.*\): \S+ \{(.*)\}$", re.M)
_TERMINATION = re.compile(r'^\[Termination "(.*)"\]', re.M)


@dataclass
class SegmentResult:
    wins: int
    losses: int
    draws: int
    time_losses: int
    files: Dict[str, str]


class SegmentInvalid(Exception):
    """The segment is not valid evidence. The reasons are fixed categories and counts of abnormal games, never a score."""

    def __init__(self, reasons: Sequence[str], files: Mapping[str, str]):
        super().__init__("; ".join(reasons))
        self.reasons, self.files = [scrub(r, 1000) for r in reasons], dict(files)


class SegmentInterrupted(Exception):
    """Stopped from outside while nothing in the archive is wrong: the segment is discarded and replayed."""

    def __init__(self, reason: str, files: Mapping[str, str]):
        super().__init__(reason)
        self.reason, self.files = reason, dict(files)


def folder_of(run_dir: Path, k: int, attempt: int) -> Path:
    return run_dir / SEGMENTS / f"{k:04d}-attempt-{attempt}"


def files_of(folder: Path, names: Sequence[str] = EVIDENCE + ("launcher.out",)) -> Dict[str, str]:
    """Run-folder-relative name to SHA-256 of the files of an attempt folder that exist."""
    return {f"{SEGMENTS}/{folder.name}/{n}": sprt_linux.file_sha256(folder / n) for n in names if (folder / n).is_file()}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def abnormal_counts(folder: Path) -> Tuple[int, int, int]:
    """Illegal moves, abandoned or disconnected games and time losses. Either file can be cut short, so the larger count of
    the log and the PGN stands."""
    texts, ends = _RESULT_TEXT.findall(read(folder / "match.log")), _TERMINATION.findall(read(folder / "match.pgn"))
    return (max(sum("illegal move" in t for t in texts), ends.count("rules infraction")),
            max(sum("disconnects" in t or "connection stalls" in t for t in texts), ends.count("abandoned")),
            max(sum("loses on time" in t for t in texts), ends.count("time forfeit")))


def validity_problems(manifest: Mapping[str, Any], folder: Path, time_losses_so_far: int) -> List[str]:
    """What makes a segment, complete or cut short, unusable as evidence. A time loss within the registered limit of the whole
    run is an ordinary result."""
    illegal, abandoned, timed = abnormal_counts(folder)
    problems = []
    if illegal:
        problems.append(f"{illegal} illegal move(s)")
    if abandoned:
        problems.append(f"{abandoned} game(s) abandoned or disconnected")
    if time_losses_so_far + timed > manifest["max_time_losses"]:
        problems.append(f"{time_losses_so_far + timed} time loss(es) in the run against the registered limit of {manifest['max_time_losses']}")
    return problems


def cut_short(manifest: Mapping[str, Any], folder: Path, k: int) -> bool:
    text = read(folder / "match.log")
    return not text.rstrip().endswith("Finished match") or len(re.findall(r"^Finished game ", text, re.M)) < manifest["segment_games"][k - 1]


def read_schedule(manifest: Mapping[str, Any], run_dir: Path) -> List[str]:
    """The registered schedule. The file is read again during a session, so its hash is checked at every read."""
    try:
        data = (run_dir / "schedule.epd").read_bytes()
    except OSError as error:
        raise ConfigError("schedule.epd cannot be read") from error
    if sha256_of(data) != manifest["schedule_sha256"]:
        raise ConfigError("schedule.epd is no longer the registered schedule")
    return data.decode("utf-8").splitlines()


def changed_inputs(manifest: Mapping[str, Any], args: argparse.Namespace) -> List[str]:
    """The jars and parameter files whose content is no longer what the manifest holds (a missing file counts as changed)."""
    out = []
    for label, path in (("new jar", args.new), ("old jar", args.old), ("new parameter file", args.new_param_overrides),
                        ("old parameter file", args.old_param_overrides)):
        expected = (manifest["files"][label] or {}).get("sha256")
        got = sprt_linux.file_sha256(Path(path)) if path and Path(path).is_file() else None
        if got != expected:
            out.append(label)
    return out


def validate_segment(manifest: Mapping[str, Any], folder: Path, k: int) -> SegmentResult:
    """A complete segment of exactly the registered slice, played with exactly the registered files and arguments."""
    run_dir, games = folder.parent.parent, manifest["segment_games"][k - 1]
    lines = slice_for(read_schedule(manifest, run_dir), manifest["segment_games"], k)
    wanted = epd_bytes(lines)
    why: List[str] = []
    if not (folder / "openings.epd").is_file() or (folder / "openings.epd").read_bytes() != wanted:
        why.append("the opening file is not the slice of the schedule")
    # The reasons of match_validation can carry the score, so only its state is used.
    verdict = spsa_tune.mv.classify_files(str(folder / "match.log"), str(folder / "match.pgn"), games,
                                          max_unterminated=manifest["concurrency"])
    if verdict.state != spsa_tune.mv.COMPLETE_CAP or verdict.complete_pairs * 2 != games or verdict.orphan_openings:
        why.append(f"the archive is {verdict.state}, not a complete fixed-count match")
    elif verdict.score[0] != "NEW":
        why.append("the first engine of the match is not NEW")
    try:
        prov = json.loads(read(folder / "provenance.json"))
        for label, got, expected in (
                ("candidate jar", prov["engines"]["new"]["sha256"], manifest["files"]["new jar"]["sha256"]),
                ("baseline jar", prov["engines"]["old"]["sha256"], manifest["files"]["old jar"]["sha256"]),
                ("opening slice", prov["opening_book"]["sha256"], sha256_of(wanted)),
                ("Cute Chess executable", prov["cutechess"]["sha256"], manifest["files"]["Cute Chess executable"]["sha256"]),
                ("launcher", prov["launcher"]["sha256"], manifest["tools"]["fixed_count_match.py"]),
                ("exit status", prov.get("exit_code", 0) or 0, 0),
                ("parameter files unchanged", prov.get("param_overrides_unchanged_after_run", True), True)):
            if got != expected:
                why.append(f"the provenance differs from the prepared run: {label}")
        for side in ("new", "old"):
            expected = (manifest["files"][f"{side} parameter file"] or {}).get("sha256")
            if ((prov.get("param_overrides") or {}).get(side) or {}).get("sha256") != expected:
                why.append(f"the provenance differs from the prepared run: {side} parameter file")
    except (KeyError, TypeError, ValueError):
        why.append("provenance.json is missing or unreadable")
    try:
        if normalize(json.loads(read(folder / "arguments.json"))["Arguments"], games) != manifest["arguments"]:
            why.append("the Cute Chess arguments differ from the prepared ones")
    except (KeyError, TypeError, ValueError):
        why.append("arguments.json is missing or unreadable")
    by_opening: Dict[str, List[str]] = {}
    for game in rsa.read_pgn(read(folder / "match.pgn")):
        by_opening.setdefault(position_key(game["FEN"]), []).append(game["White"])
    if set(by_opening) != {position_key(line) for line in lines} or any(sorted(w) != ["NEW", "OLD"] for w in by_opening.values()):
        why.append("the PGN does not play every opening of the slice exactly twice with the colours reversed")
    if why:
        raise SegmentInvalid(why, files_of(folder))
    return SegmentResult(verdict.score[1], verdict.score[2], verdict.score[3], abnormal_counts(folder)[2], files_of(folder, EVIDENCE))


def launch(command: Sequence[str], out_path: Path) -> int:
    """Runs the launcher with its output in a file, not a pipe: it echoes every Cute Chess line, and a broken pipe after the
    death of this process would raise in it and kill the match. Popen and not subprocess.run, which kills its child on Ctrl+C.
    On POSIX the file is locked before the launcher starts. The lock belongs to the open file description, which the launcher
    and its children inherit as stdout, so it outlives this process and ends when the last of them has exited. A resume reads
    it with `launcher_held`. On Windows the open handle itself plays that part."""
    with Path(out_path).open("wb") as out:
        if os.name != "nt":
            import fcntl
            fcntl.flock(out.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return subprocess.Popen(list(command), stdout=out, stderr=subprocess.STDOUT).wait()


def launcher_held(out_path: Path) -> bool:
    """True while a launcher of an earlier session, or one of its children, still has its output file open: a launcher in
    preflight or finalizing has no cutechess-cli, so the process list cannot show it. A missing file means that no launcher
    was started. Nothing is signalled."""
    if not out_path.is_file():
        return False
    if os.name == "nt":  # a file open in another process cannot be renamed, not even onto itself
        try:
            os.rename(out_path, out_path)
        except PermissionError:
            return True
        return False
    import fcntl
    with out_path.open("rb") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
    return False


def launcher_command(manifest: Mapping[str, Any], args: argparse.Namespace, folder: Path, games: int) -> List[str]:
    path = lambda name: os.path.abspath(folder / name)  # noqa: E731
    command = [sys.executable, "-I", str(Path(fcm.__file__).resolve()), "--new", os.path.abspath(args.new), "--old",
               os.path.abspath(args.old), "--games", str(games), "--seed", str(manifest["seed"]), "--tc", manifest["tc"],
               "--concurrency", str(manifest["concurrency"]), "--engine-threads", str(manifest["threads"]),
               "--openings-file", path("openings.epd"), "--opening-order", "sequential", "--log-path", path("match.log"),
               "--pgn-path", path("match.pgn"), "--provenance-path", path("provenance.json"),
               "--argument-manifest-path", path("arguments.json"), "--no-postprocess"]
    for side in ("new", "old"):
        for option in engine_options(manifest["hash"], manifest[f"{side}_option"]):
            command += [f"--{side}-option", option]
        if manifest["files"][f"{side} parameter file"]:
            command += [f"--{side}-param-overrides", os.path.abspath(getattr(args, f"{side}_param_overrides"))]
    return command


def play_segment(manifest: Mapping[str, Any], run_dir: Path, args: argparse.Namespace, k: int, attempt: int) -> SegmentResult:
    folder = folder_of(run_dir, k, attempt)
    try:
        folder.mkdir(parents=True)
    except FileExistsError as error:
        raise ConfigError(f"{folder.name} already exists: an attempt folder is never reused") from error
    games = manifest["segment_games"][k - 1]
    (folder / "openings.epd").write_bytes(epd_bytes(slice_for(read_schedule(manifest, run_dir), manifest["segment_games"], k)))
    status = launch(launcher_command(manifest, args, folder, games), folder / "launcher.out")
    so_far = read_state(RunLog(run_dir / LEDGER).records()).time_losses
    reasons = validity_problems(manifest, folder, so_far) + ([f"the launcher exited with status {status}"] if status not in (0, 2) else [])
    # The launcher hashed the files before the match. A change after that is not visible in its provenance.
    reasons += [f"{label} changed during the segment" for label in changed_inputs(manifest, args)]
    if status == STATUS_PAUSED and not reasons:
        raise SegmentInterrupted("stopped on request", files_of(folder))
    if reasons:
        raise SegmentInvalid(reasons, files_of(folder))
    return validate_segment(manifest, folder, k)


def commit(manifest: Mapping[str, Any], run_dir: Path, log: RunLog, result: SegmentResult, k: int, attempt: int,
           session: int, recovered: bool = False) -> None:
    """The match is validated and counted exactly once: every evidence file and, on POSIX, the attempt folder and the segments
    folder are flushed first, then one ledger line is appended. Windows cannot open a directory for fsync."""
    folder = folder_of(run_dir, k, attempt)
    # Files are opened for writing because Windows flushes only a handle that can write.
    paths = [(folder / name, os.O_RDWR) for name in EVIDENCE] + ([] if os.name == "nt" else [(folder, os.O_RDONLY), (folder.parent, os.O_RDONLY)])
    for path, mode in paths:
        fd = os.open(path, mode)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    s = read_state(log.records())
    llr, _ = decide(s.wins + result.wins, s.losses + result.losses, s.draws + result.draws, manifest)
    log.append("segment_end", k=k, attempt=attempt, session=session, wins=result.wins, losses=result.losses, draws=result.draws,
               time_losses=result.time_losses, recovered=recovered, files=result.files, llr=llr)


def quarantine(log: RunLog, k: int, attempt: int, error: SegmentInvalid) -> None:
    log.append("segment_quarantined", k=k, attempt=attempt, reasons=error.reasons, files=error.files)


def live_matches() -> List[str]:
    """Cute Chess processes that are alive. A process list that cannot be read counts as a live match, because a match that
    is still playing would write into the archive that a resume is about to judge. Nothing is ever signalled."""
    checks = [["tasklist", "/FI", "IMAGENAME eq cutechess-cli.exe", "/NH", "/FO", "CSV"]] if os.name == "nt" else [["pgrep", "-x", "cutechess-cli"]]
    if os.name != "nt" and sprt_linux.is_wsl():
        checks.append(["tasklist.exe", "/FI", "IMAGENAME eq cutechess-cli.exe", "/NH", "/FO", "CSV"])
    found = []
    for command in checks:
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            found.append(f"unknown: {command[0]} could not be run")
            continue
        if command[0] == "pgrep":  # 0 a process matched, 1 none, anything else is an error
            found += [f"cutechess-cli pid {pid}" for pid in done.stdout.split()] if done.returncode == 0 else \
                [] if done.returncode == 1 else [f"unknown: pgrep exited with {done.returncode}"]
        else:
            rows = [row for row in done.stdout.splitlines() if "cutechess-cli.exe" in row.lower()]
            found += [f"cutechess-cli.exe pid {row.split(',')[1].strip(chr(34))}" for row in rows]
            if done.returncode != 0 and not rows:
                found.append(f"unknown: tasklist exited with {done.returncode}")
    return found


def recover(manifest: Mapping[str, Any], run_dir: Path, state: State, log: RunLog) -> None:
    """Settles the segment that was started and has no outcome, after a stop or a crash of the supervisor. The archive
    decides, and no choice is left to a person: a valid complete one is committed, a cut one that is clean is discarded and
    replayed once, and anything that holds a problem is quarantined."""
    d = state.dangling
    k, attempt = d["k"], d["attempt"]
    folder = folder_of(run_dir, k, attempt)
    problems = validity_problems(manifest, folder, state.time_losses)
    if problems:
        say(f"Segment {k} attempt {attempt} was found in flight and holds a validity problem: {'; '.join(problems)}.")
        return quarantine(log, k, attempt, SegmentInvalid(problems, files_of(folder)))
    try:
        result = validate_segment(manifest, folder, k)
    except SegmentInvalid as invalid:
        if not cut_short(manifest, folder, k):
            return quarantine(log, k, attempt, invalid)
        if state.discards.get(k, 0) >= 1:
            return quarantine(log, k, attempt, SegmentInvalid(["interrupted twice"], files_of(folder)))
        reason = "found cut short after an interruption of the supervisor or the match"
        say(f"Segment {k} attempt {attempt} was {reason}: it is discarded and replayed. Nothing of it is counted.")
        return log.append("segment_discarded", k=k, attempt=attempt, reason=reason, files=files_of(folder))
    say(f"Segment {k} attempt {attempt} finished before the interruption and is valid: it is committed, not replayed.")
    commit(manifest, run_dir, log, result, k, attempt, d["session"], recovered=True)


def resolve(run_dir: Path, resolution: str, reason: str) -> None:
    """Records the decision of a person on the open quarantine. There is no resolution that counts the segment."""
    reason = scrub(reason, max(len(reason), 1)).strip()
    if resolution not in ("replay", "invalid") or not reason:
        raise ConfigError("a resolution is replay or invalid, and needs a written reason")
    refuse_windows_drive(run_dir)
    handle = lock(run_dir / LEDGER)
    try:
        log = RunLog(run_dir / LEDGER)
        repair_tail(log.path)
        q = read_state(log.records()).quarantined
        if q is None:
            raise ConfigError("there is no open quarantine to resolve")
        if q.get("resolution") == "invalid" and resolution == "replay":
            raise ConfigError("the run was resolved as invalid and cannot be replayed")
        if resolution == "replay":  # a replay buries this attempt's evidence, so the evidence must be what was quarantined
            changed = [name for name, sha in q["files"].items()
                       if not (run_dir / name).is_file() or sprt_linux.file_sha256(run_dir / name) != sha]
            if changed:
                raise ConfigError("the quarantined evidence changed or is missing, so it cannot be replayed: " + ", ".join(changed))
        log.append("quarantine_resolved", k=q["k"], attempt=q["attempt"], resolution=resolution, reason=reason)
        if resolution == "invalid":
            log.append("run_end", state="INVALID", reason="the run is invalid and its counts are not read: " + reason)
            write_summary(run_dir)
        say(f"Segment {q['k']} attempt {q['attempt']} was resolved as {resolution}.")
    finally:
        handle.close()


def abandon(run_dir: Path, reason: str) -> None:
    """Ends a run that will not be continued. It is reported as INTERRUPTED, with its counts, and cannot be resumed."""
    reason = scrub(reason, max(len(reason), 1)).strip()
    if not reason:
        raise ConfigError("abandoning a run needs a written reason")
    refuse_windows_drive(run_dir)
    handle = lock(run_dir / LEDGER)
    try:
        log = RunLog(run_dir / LEDGER)
        repair_tail(log.path)
        state = read_state(log.records())
        if state.ended:
            raise ConfigError(f"the run already ended in {state.ended['state']}")
        if invalid_resolution(state):
            raise ConfigError("the run was resolved as invalid and is not abandoned: end it with `resolve --invalid`")
        manifest = load_manifest(run_dir)
        llr, _ = decide(state.wins, state.losses, state.draws, manifest)
        log.append("run_end", state="ABANDONED", wins=state.wins, losses=state.losses, draws=state.draws, llr=llr, reason=reason)
        write_summary(run_dir)
        say("The run was abandoned. It is reported as INTERRUPTED and cannot be continued.")
    finally:
        handle.close()


def pause(run_dir: Path) -> None:
    """Asks the running supervisor to stop at the next segment boundary. Only creates the PAUSE file, so it may be used on
    a run folder that is not writable as a ledger (under WSL, the hard stop of a native run calls it from there)."""
    load_manifest(run_dir)
    # Written whole and closed first, then renamed over PAUSE: on Windows the supervisor cannot unlink a file that is still open.
    fd, name = tempfile.mkstemp(dir=run_dir, prefix="PAUSE-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("pause requested\n")
    os.replace(name, run_dir / "PAUSE")
    say("A pause is requested: the segment in play is finished and counted, then the run stops.")


# ----------------------------------------------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------------------------------------------

def summary(run_dir: Path) -> Dict[str, Any]:
    """The state of a run. Only H1, H0 and CAP are results: a run that was paused and never continued, or abandoned, is
    INTERRUPTED whatever its LLR, and an INVALID run is not read at all."""
    manifest = load_manifest(run_dir)
    records = RunLog(run_dir / LEDGER).records()
    state = read_state(records)
    ended = state.ended["state"] if state.ended else None
    shown = "INVALID" if invalid_resolution(state) else ended if ended in ("H1", "H0", "CAP") else "INTERRUPTED"
    data: Dict[str, Any] = {
        "state": shown, "abandoned": ended == "ABANDONED", "segments_committed": len(state.committed),
        "segments_planned": len(manifest["segment_games"]),
        "discarded": [{"k": r["k"], "attempt": r["attempt"], "reason": r["reason"]} for r in records if r["event"] == "segment_discarded"],
        "quarantined": [{"k": r["k"], "attempt": r["attempt"], "reasons": r["reasons"]} for r in records if r["event"] == "segment_quarantined"],
        "resolved": [{"k": r["k"], "attempt": r["attempt"], "resolution": r["resolution"], "reason": r["reason"]}
                     for r in records if r["event"] == "quarantine_resolved"],
        "recovered": [r["k"] for r in state.committed if r["recovered"]],
        "open_quarantine": state.quarantined and {"k": state.quarantined["k"], "attempt": state.quarantined["attempt"]}}
    if shown != "INVALID":
        per_session: Dict[str, int] = {}
        for r in state.committed:
            per_session[str(r["session"])] = per_session.get(str(r["session"]), 0) + r["wins"] + r["losses"] + r["draws"]
        data.update(wins=state.wins, losses=state.losses, draws=state.draws, games=state.games, time_losses=state.time_losses,
                    llr=decide(state.wins, state.losses, state.draws, manifest)[0],
                    lower_bound=math.log(manifest["beta"] / (1 - manifest["alpha"])),
                    upper_bound=math.log((1 - manifest["beta"]) / manifest["alpha"]), games_per_session=per_session)
    return data


def format_summary(data: Mapping[str, Any]) -> str:
    lines = [f"state {data['state']}" + (" (abandoned)" if data["abandoned"] else "")
             + f", {data['segments_committed']} of {data['segments_planned']} segments committed"]
    if data["state"] == "INVALID":
        lines.append("the run is invalid and its counts are not read")
    else:
        lines += [f"games {data['games']}: wins {data['wins']}, losses {data['losses']}, draws {data['draws']}, time losses {data['time_losses']}",
                  f"LLR {data['llr']:.3f}, bounds {data['lower_bound']:.3f} and {data['upper_bound']:.3f}",
                  "games per session: " + ", ".join(f"{s}: {n}" for s, n in data["games_per_session"].items())]
    if data["state"] == "INTERRUPTED":
        lines.append("INTERRUPTED is not a result, whatever the LLR")
    lines += [f"discarded segment {d['k']} attempt {d['attempt']}: {d['reason']}" for d in data["discarded"]]
    lines += [f"quarantined segment {q['k']} attempt {q['attempt']}: {'; '.join(q['reasons'])}" for q in data["quarantined"]]
    lines += [f"resolved segment {r['k']} attempt {r['attempt']} as {r['resolution']}: {r['reason']}" for r in data["resolved"]]
    lines += [f"recovered segment {k} (finished before an interruption and committed on resume)" for k in data["recovered"]]
    if data["open_quarantine"]:
        lines.append(f"segment {data['open_quarantine']['k']} is quarantined: nothing is played until it is resolved")
    return "\n".join(lines)


def write_summary(run_dir: Path) -> None:
    sprt_linux.write_json(run_dir / "summary.json", summary(run_dir))


# ----------------------------------------------------------------------------------------------------------------
# The run
# ----------------------------------------------------------------------------------------------------------------

END_REASONS = {"H1": "the LLR reached the upper bound", "H0": "the LLR reached the lower bound",
               "CAP": "the cap of games was reached without a bound"}


def say(text: str) -> None:
    print(text, flush=True)


def finish(manifest: Mapping[str, Any], run_dir: Path, log: RunLog, state: State, llr: float, outcome: str) -> None:
    """The committed PGNs are joined in segment order for the reporting scripts, then the run ends."""
    joined = b"".join((run_dir / name).read_bytes().rstrip(b"\r\n") + b"\n\n" for r in state.committed
                      for name in [f"{SEGMENTS}/{folder_of(run_dir, r['k'], r['attempt']).name}/match.pgn"])
    with (run_dir / "match.pgn").open("wb") as handle:
        handle.write(joined)
        handle.flush()
        os.fsync(handle.fileno())
    log.append("run_end", state=outcome, wins=state.wins, losses=state.losses, draws=state.draws, llr=llr, reason=END_REASONS[outcome])
    (run_dir / "PAUSE").unlink(missing_ok=True)
    write_summary(run_dir)
    say(f"The run ended in {outcome} ({END_REASONS[outcome]}): {state.games} games, LLR {llr:.3f}.")


def halt_message(state: State, llr: float) -> str:
    q = state.quarantined
    if invalid_resolution(state):
        return (f"Segment {q['k']} attempt {q['attempt']} was resolved as invalid, so the run is invalid and its counts are not "
                "read. Nothing more is played. Complete it with `resolve --invalid --reason TEXT`.")
    return (f"Segment {q['k']} attempt {q['attempt']} is quarantined and nothing more is played. Reasons: "
            f"{'; '.join(q.get('reasons', []))}. Its evidence is in {SEGMENTS}/{q['k']:04d}-attempt-{q['attempt']}/. "
            f"The committed segments hold {state.games} games with LLR {llr:.3f}, without that segment. "
            "Resolve it with `resolve --replay --reason TEXT` (a cause outside both engines) or `resolve --invalid --reason TEXT`.")


def run(args: argparse.Namespace, run_dir: Path) -> int:
    """0 decided, 2 paused, 3 halted on a quarantined segment, 1 refused."""
    try:
        refuse_windows_drive(run_dir)
        manifest = load_manifest(run_dir)
        handle = lock(run_dir / LEDGER)
        try:
            return supervise(manifest, run_dir, args)
        finally:
            handle.close()
    except ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def trust_committed(manifest: Mapping[str, Any], run_dir: Path, r: Mapping[str, Any]) -> None:
    """A committed record must name every evidence file, and its counts must be what the archive gives (the archive itself
    has been checked against the recorded hashes). Anything else refuses the resume, naming the segment."""
    folder = folder_of(run_dir, r["k"], r["attempt"])
    missing = [n for n in EVIDENCE if f"{SEGMENTS}/{folder.name}/{n}" not in r["files"]]
    if missing:
        raise ConfigError(f"committed segment {r['k']} does not name every evidence file: " + ", ".join(missing))
    try:
        derived = validate_segment(manifest, folder, r["k"])
    except SegmentInvalid as error:
        raise ConfigError(f"committed segment {r['k']} is not valid evidence in its archive: {error}") from error
    if (derived.wins, derived.losses, derived.draws, derived.time_losses) != tuple(r[key] for key in ("wins", "losses", "draws", "time_losses")):
        raise ConfigError(f"committed segment {r['k']} has counts that differ from its archive")


def supervise(manifest: Mapping[str, Any], run_dir: Path, args: argparse.Namespace) -> int:
    check_identity(manifest, run_dir, args)
    alive = live_matches()
    if alive:
        raise ConfigError("a Cute Chess match is alive or cannot be ruled out, so nothing is launched and nothing is stopped: "
                          + "; ".join(alive))
    log = RunLog(run_dir / LEDGER)
    torn = repair_tail(log.path)
    if torn:
        say(f"A torn last ledger line was set aside as {torn.name}.")
    state = read_state(log.records())
    changed = [name for r in state.committed for name, sha in r["files"].items()
               if not (run_dir / name).is_file() or sprt_linux.file_sha256(run_dir / name) != sha]
    if changed:
        raise ConfigError("a committed file changed or is missing: " + ", ".join(changed))
    for r in state.committed:  # the ledger is trusted only as far as the hash-verified archive agrees with it
        trust_committed(manifest, run_dir, r)
    if state.ended:
        if state.ended["state"] in ("INVALID", "ABANDONED"):
            raise ConfigError(f"the run ended as {state.ended['state']} and cannot be continued")
        say(f"The run already ended in {state.ended['state']}.")
        return 0
    if state.sessions and not args.resume:
        raise ConfigError("the ledger already has a session: pass --resume to continue it")
    if state.dangling and launcher_held(folder_of(run_dir, state.dangling["k"], state.dangling["attempt"]) / "launcher.out"):
        raise ConfigError(f"the launcher of segment {state.dangling['k']} attempt {state.dangling['attempt']} still has its "
                          "launcher.out open, so it may be running: nothing is launched and nothing is stopped")
    session = state.sessions + 1
    log.append("session_start", session=session)
    if state.dangling:
        recover(manifest, run_dir, state, log)
    while True:
        state = read_state(log.records())
        llr, outcome = decide(state.wins, state.losses, state.draws, manifest)
        if state.quarantined:
            say(halt_message(state, llr))
            return STATUS_HALTED
        if outcome:  # a decision wins over a pending pause
            finish(manifest, run_dir, log, state, llr, outcome)
            return 0
        if (run_dir / "PAUSE").exists():
            log.append("paused", next_k=state.next_k)
            (run_dir / "PAUSE").unlink()
            say(f"Paused after {len(state.committed)} segment(s): {state.games} games, LLR {llr:.3f}. Continue with `run --resume`.")
            return STATUS_PAUSED
        k = state.next_k
        attempt = state.attempts.get(k, 0) + 1
        log.append("segment_start", k=k, attempt=attempt, session=session)
        try:
            result = play_segment(manifest, run_dir, args, k, attempt)
        except SegmentInterrupted as stop:
            if state.discards.get(k, 0) >= 1:
                quarantine(log, k, attempt, SegmentInvalid(["interrupted twice"], stop.files))
                continue
            log.append("segment_discarded", k=k, attempt=attempt, reason=stop.reason, files=stop.files)
            say(f"Segment {k} was stopped from outside and discarded; it is replayed on the next run. Nothing of it is counted.")
            return STATUS_PAUSED
        except SegmentInvalid as invalid:
            quarantine(log, k, attempt, invalid)
            continue
        commit(manifest, run_dir, log, result, k, attempt, session)
        state = read_state(log.records())
        say(f"Segment {k} of {len(manifest['segment_games'])} counted: {state.games} games, LLR {decide(state.wins, state.losses, state.draws, manifest)[0]:.3f}.")


# ----------------------------------------------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        s = sub.add_parser(name)
        s.add_argument("--run-dir", required=True)
        s.add_argument("--new", required=True, help="Candidate engine jar.")
        s.add_argument("--old", required=True, help="Baseline engine jar.")
        s.add_argument("--openings-file", required=True, help="EPD book.")
        s.add_argument("--new-param-overrides", default="", metavar="FILE")
        s.add_argument("--old-param-overrides", default="", metavar="FILE")
        if name == "run":
            s.add_argument("--resume", action="store_true", help="Continue a ledger that already has a session.")
        if name == "prepare":
            s.add_argument("--seed", type=int, required=True)
            s.add_argument("--max-time-losses", type=int, required=True, help="Limit for the whole run, from its preregistration.")
            s.add_argument("--segment-pairs", type=int, default=32)
            s.add_argument("--cap-games", type=int, default=10000)
            s.add_argument("--elo0", type=float, default=0.0)
            s.add_argument("--elo1", type=float, default=5.0)
            s.add_argument("--alpha", type=float, default=0.05)
            s.add_argument("--beta", type=float, default=0.05)
            s.add_argument("--tc", default="5+0.05")
            s.add_argument("--concurrency", type=int, default=6)
            s.add_argument("--hash", type=int, default=16)
            s.add_argument("--threads", type=int, default=1)
            s.add_argument("--new-option", action="append", default=[], metavar="NAME=VALUE")
            s.add_argument("--old-option", action="append", default=[], metavar="NAME=VALUE")
    s = sub.add_parser("resolve", help="Record the decision of a person on the open quarantine.")
    s.add_argument("--run-dir", required=True)
    way = s.add_mutually_exclusive_group(required=True)
    way.add_argument("--replay", action="store_true", help="The cause lies outside both engines: play the same openings again.")
    way.add_argument("--invalid", action="store_true", help="The engines may be the cause: the run ends unread.")
    s.add_argument("--reason", required=True, help="The written reason, from the logs.")
    s = sub.add_parser("abandon", help="End a run that will not be continued.")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--reason", required=True)
    for name, text in (("pause", "Stop at the next segment boundary."), ("summary", "Print and write the state of a run.")):
        sub.add_parser(name, help=text).add_argument("--run-dir", required=True)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    run_dir = Path(args.run_dir)
    try:
        if args.command == "run":
            return run(args, run_dir)
        if args.command == "prepare":
            manifest = prepare(args, run_dir)
            say(f"Prepared {len(manifest['segment_games'])} segments for a cap of {manifest['cap_games']} games. "
                f"Schedule SHA-256 {manifest['schedule_sha256']}.")
        elif args.command == "resolve":
            resolve(run_dir, "replay" if args.replay else "invalid", args.reason)
        elif args.command == "abandon":
            abandon(run_dir, args.reason)
        elif args.command == "pause":
            pause(run_dir)
        else:
            data = summary(run_dir)
            say(format_summary(data))
            if not on_windows_drive(run_dir):
                write_summary(run_dir)
    except ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
