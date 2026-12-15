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
import subprocess
import sys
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
TOOLS = ("sprt_linux.py", "fixed_count_match.py", "match_validation.py", "spsa_tune.py", "release-sprt-analyze.py",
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


def engine_options(args: argparse.Namespace, side: str) -> List[str]:
    return [f"Hash={args.hash}"] + list(getattr(args, f"{side}_option"))


def check_settings(args: argparse.Namespace) -> None:
    if not (args.elo0 < args.elo1 and 0 < args.alpha < 0.5 and 0 < args.beta < 0.5):
        raise ConfigError("elo0 must be below elo1, and alpha and beta between 0 and 0.5")
    if args.seed < 0 or args.max_time_losses < 0 or args.concurrency < 1 or args.hash < 1 or args.threads < 1 or not args.tc:
        raise ConfigError("seed and max-time-losses must not be negative, concurrency, hash and threads must be positive")
    for option in [*args.new_option, *args.old_option]:
        name, separator, _ = option.partition("=")
        if not separator or name.lower() in ("hash", "threads"):
            raise ConfigError(f"an extra engine option is NAME=VALUE, and Hash and Threads have their own flags: {scrub(option)}")
        if sprt_linux.redact_option(option) != option:
            raise ConfigError(f"engine option {name} names a local file, which a segmented run does not support")


def prepare(args: argparse.Namespace, run_dir: Path) -> Dict[str, Any]:
    """Writes schedule.epd, manifest.json and the first ledger record. Nothing is played."""
    if any((run_dir / name).exists() for name in ("manifest.json", "schedule.epd", LEDGER, "segments")):
        raise ConfigError("the run folder is already prepared: a run is never overwritten")
    check_settings(args)
    sizes = segment_games(args.cap_games, args.segment_pairs)
    current = identity(args)
    schedule = epd_bytes(build_schedule(Path(args.openings_file).read_bytes(), args.seed, args.cap_games // 2))
    template = fcm.build_arguments("java", "new.jar", "old.jar", args.tc, sizes[0], args.concurrency, args.threads,
                                   engine_options(args, "new"), engine_options(args, "old"), "match.pgn", "openings.epd",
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


def decide(wins: int, losses: int, draws: int, manifest: Mapping[str, Any]) -> Tuple[float, Optional[str]]:
    llr = rsa.cutechess_llr(wins, losses, draws, manifest["elo0"], manifest["elo1"])
    alpha, beta = manifest["alpha"], manifest["beta"]
    if llr >= math.log((1 - beta) / alpha):
        return llr, "H1"
    if llr <= math.log(beta / (1 - alpha)):
        return llr, "H0"
    return llr, "CAP" if wins + losses + draws >= manifest["cap_games"] else None


# ----------------------------------------------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare",):
        s = sub.add_parser(name)
        s.add_argument("--run-dir", required=True)
        s.add_argument("--new", required=True, help="Candidate engine jar.")
        s.add_argument("--old", required=True, help="Baseline engine jar.")
        s.add_argument("--openings-file", required=True, help="EPD book.")
        s.add_argument("--new-param-overrides", default="", metavar="FILE")
        s.add_argument("--old-param-overrides", default="", metavar="FILE")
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
    return parser
