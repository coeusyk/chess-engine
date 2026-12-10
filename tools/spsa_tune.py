#!/usr/bin/env python3
"""A minimal SPSA tuning loop for evaluation parameters (#410), built on the existing match tooling.

SPSA was chosen on the synthetic comparison of #443 (docs/engineering/investigations/2026-12-07-tuning-optimizer-comparison.md).
This script adds no match runner: every iteration is one fixed-count match of `tools/fixed_count_match.py`, validated by
`tools/match_validation.py`, between a plus engine (NEW) and a minus engine (OLD) of the same jar that differ only in their
`--param-overrides` file. The engine stays in charge of rejecting a bad value: the launcher starts each side's exact command,
and refuses the iteration unless the engine echoed exactly the parameters of its file.

Properties and where they are enforced (docs/engineering/spsa-tuning-loop.md has the full text):
  fail closed       fixed_count_match.verify_param_overrides (echo check, exit status, ignored-parameter warning); a perturbation
                    that rounds to the same integer on both sides, a start outside the range or an unknown config key stops the run
  reproducible      every random draw is a function of (seed, iteration) and the log records theta, delta, both vectors, the match
                    seed, the counts and the SHA-256 of the engine jar, of the opening book and of the config
  paired openings   one match per iteration with -repeat, so plus and minus play each opening twice with the colours reversed;
                    the iteration is refused unless every opening pair is complete
  exact budget      budget = counted + discarded + unspent, checked on every start. An iteration is charged in full when it starts
                    and counted as a result only when its match is a complete, normal one. A crashed, interrupted, abandoned,
                    incomplete or overrun match, or one with an illegal move or more than max_time_forfeits_per_iteration
                    (default 1) time forfeits, is a discard: charged, never counted, never moves theta, and stops the run
  resume            the log is the only state. `--resume` rebuilds theta from the iterations that ended, turns an iteration that
                    started and never ended into a discard, and replays that iteration with the same seeds in a new attempt folder

Usage:
  spsa_tune.py run --config C --jar J --openings-file B --run-dir D [--resume]
  spsa_tune.py match --config C --jar J --openings-file B --run-dir D --label L --games N --seed S --new KIND --old KIND
      (KIND is production, start (the config's planted start) or final (the run's final vector); the same KIND on
      both sides is the null match, played with one shared parameter file; see docs/engineering/spsa-tuning-loop.md)
  spsa_tune.py summary --run-dir D
Exit status: 0 finished, 3 an iteration was discarded and the run stopped, 1 refused or failed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixed_count_match as fcm  # noqa: E402
import match_validation as mv  # noqa: E402
import tuning_qualification as tq  # noqa: E402

SCHEMA = "spsa-log/1"
LOG_NAME = "spsa-log.jsonl"
KEYS = {"parameters", "start", "seed", "budget_games", "games_per_iteration", "a", "c", "alpha", "gamma",
        "stability_fraction", "tail_fraction", "tc", "concurrency", "max_time_forfeits_per_iteration", "hash_mb",
        "resign_twosided"}
# resign_twosided (#403) has no DEFAULTS entry on purpose: absent means the one-sided rule of every qualified run, and a
# config that leaves it out keeps the canonical form, and so the config_sha256, it had before the key existed.
# Settings of the #443 comparison, fixed before any simulated or real run: no grid search is run here.
# An iteration with more time forfeits than max_time_forfeits_per_iteration, or with any illegal move, is a discard.
DEFAULTS = {"a": 0.002, "c": 0.5, "alpha": 0.602, "gamma": 0.101, "stability_fraction": 0.1, "tail_fraction": 0.2,
            "tc": "5+0.05", "concurrency": 6, "max_time_forfeits_per_iteration": 1,
            "hash_mb": 16}  # Hash 16 is the strength policy's value; the engine default of 64 MB is not what its matches use
STOPPED_ON_DISCARD = 3


class ConfigError(Exception):
    """The configuration or the state of the run cannot be used, and nothing was played."""


class MatchInvalid(Exception):
    """The match of an iteration is not a complete, normal, paired match: it is a discard, never a result."""


@dataclass(frozen=True)
class Param:
    name: str
    production: int
    radius: int


@dataclass(frozen=True)
class Config:
    params: Tuple[Param, ...]
    start: Dict[str, int]
    seed: int
    budget_games: int
    games_per_iteration: int
    a: float
    c: float
    alpha: float
    gamma: float
    stability_fraction: float
    tail_fraction: float
    tc: str
    concurrency: int
    max_time_forfeits: int
    hash_mb: int
    canonical: Dict[str, Any]
    resign_twosided: bool = False

    @property
    def iterations(self) -> int:
        return self.budget_games // self.games_per_iteration

    @property
    def sha256(self) -> str:
        return hashlib.sha256(json.dumps(self.canonical, sort_keys=True).encode("utf-8")).hexdigest()

    def theta_of(self, values: Dict[str, int]) -> List[float]:
        return [(values.get(p.name, p.production) - p.production) / p.radius for p in self.params]


def load_config(raw: Dict[str, Any]) -> Config:
    unknown = sorted(set(raw) - KEYS)
    if unknown:
        raise ConfigError(f"unknown config key(s) {unknown}: a mistyped key must not fall back to a default")
    merged = {**DEFAULTS, **raw}
    for needed in ("parameters", "seed", "budget_games", "games_per_iteration"):
        if needed not in merged:
            raise ConfigError(f"the config has no '{needed}'")
    params = []
    for entry in merged["parameters"]:
        if set(entry) != {"name", "production", "radius"}:
            raise ConfigError(f"a parameter needs exactly name, production and radius, got {sorted(entry)}")
        p = Param(str(entry["name"]), int(entry["production"]), int(entry["radius"]))
        if p.name == "CONTEMPT_VALUE":
            raise ConfigError("CONTEMPT_VALUE has no effect under UCI and cannot be tuned through overrides")
        if p.radius < 4:
            raise ConfigError(f"{p.name}: radius {p.radius} is too small, a perturbation could round to nothing (minimum 4)")
        params.append(p)
    if not params or len({p.name for p in params}) != len(params):
        raise ConfigError("the parameters are empty or repeat a name")
    gpi, budget = int(merged["games_per_iteration"]), int(merged["budget_games"])
    if gpi < 2 or gpi % 2:
        raise ConfigError("games_per_iteration must be an even number of at least 2 (opening pairs)")
    if budget < gpi:
        raise ConfigError("budget_games is smaller than one iteration")
    start = {str(k): int(v) for k, v in merged.get("start", {}).items()}
    if not set(start) <= {p.name for p in params}:
        raise ConfigError("start names a parameter that is not tuned")
    for name in ("concurrency", "max_time_forfeits_per_iteration", "hash_mb"):
        if isinstance(merged[name], bool) or not isinstance(merged[name], int):
            raise ConfigError(f"{name} must be an integer, got {merged[name]!r}")
    if "resign_twosided" in merged and not isinstance(merged["resign_twosided"], bool):
        raise ConfigError(f"resign_twosided must be true or false, got {merged['resign_twosided']!r}")
    for name in ("a", "c", "alpha", "gamma", "stability_fraction", "tail_fraction"):
        if isinstance(merged[name], bool) or not isinstance(merged[name], (int, float)) or not math.isfinite(merged[name]):
            raise ConfigError(f"{name} must be a finite number, got {merged[name]!r}")
    cfg = Config(tuple(params), start, int(merged["seed"]), budget, gpi, float(merged["a"]), float(merged["c"]),
                 float(merged["alpha"]), float(merged["gamma"]), float(merged["stability_fraction"]),
                 float(merged["tail_fraction"]), str(merged["tc"]), int(merged["concurrency"]),
                 int(merged["max_time_forfeits_per_iteration"]), int(merged["hash_mb"]), {**merged, "start": start},
                 resign_twosided=bool(merged.get("resign_twosided", False)))
    if cfg.a <= 0 or cfg.c <= 0 or not 0 < cfg.tail_fraction <= 1:
        raise ConfigError("a and c must be positive and tail_fraction in (0, 1]")
    # Ranges of the SPSA gain exponents (Spall: alpha in (0.5, 1], gamma in (0, alpha)), of the stability constant
    # A = stability_fraction * iterations (a fraction of the run, not above all of it) and of the Cute Chess concurrency.
    if not 0.5 < cfg.alpha <= 1.0:
        raise ConfigError(f"alpha {cfg.alpha} must be in (0.5, 1]")
    if not 0.0 < cfg.gamma < cfg.alpha:
        raise ConfigError(f"gamma {cfg.gamma} must be above 0 and below alpha")
    if not 0.0 <= cfg.stability_fraction <= 1.0:
        raise ConfigError(f"stability_fraction {cfg.stability_fraction} must be in [0, 1]")
    if not 1 <= cfg.concurrency <= 256:
        raise ConfigError(f"concurrency {cfg.concurrency} must be in 1..256")
    if cfg.hash_mb < 1:
        raise ConfigError(f"hash_mb {cfg.hash_mb} must be positive")
    if not 0 <= cfg.max_time_forfeits <= cfg.games_per_iteration:
        raise ConfigError("max_time_forfeits_per_iteration must be between 0 and games_per_iteration")
    # The perturbation shrinks as c / k^gamma. Plus and minus are two reals at least c_k * radius apart even when one of
    # them is clipped at the range edge, and two reals one apart or more round to different integers, so a last
    # perturbation of one whole value or more means plan_iteration can never find plus and minus equal.
    smallest = min(p.radius for p in params)
    if cfg.c / cfg.iterations ** cfg.gamma * smallest < 1.0:
        raise ConfigError(f"c {cfg.c} shrinks below one whole value of the smallest radius ({smallest}) by iteration "
                          f"{cfg.iterations}: widen the radius, raise c or lower the iteration count")
    if any(abs(t) > 1.0 for t in cfg.theta_of(cfg.start)):
        raise ConfigError("start lies outside production +/- radius")
    return cfg


def clip(x: float) -> float:
    return -1.0 if x < -1.0 else 1.0 if x > 1.0 else x


def values_at(cfg: Config, theta: Sequence[float]) -> Dict[str, int]:
    return {p.name: p.production + int(round(clip(t) * p.radius)) for p, t in zip(cfg.params, theta)}


def measured_elo(wins: int, losses: int, draws: int) -> float:
    """Elo of the plus side from one match, with the 0.5 floor of the comparison (a shutout stays finite)."""
    return 400.0 * math.log10(max(wins + draws / 2.0, 0.5) / max(losses + draws / 2.0, 0.5))


def plan_iteration(cfg: Config, k: int, theta: Sequence[float]) -> Dict[str, Any]:
    """Everything one iteration needs, as a pure function of the config, k and theta (nothing else is random)."""
    rng = random.Random(f"{cfg.seed}-delta-{k}")
    delta = [rng.choice((-1, 1)) for _ in cfg.params]
    a_k = cfg.a / (cfg.stability_fraction * cfg.iterations + k) ** cfg.alpha
    c_k = cfg.c / k ** cfg.gamma
    plus_theta = [clip(t + c_k * d) for t, d in zip(theta, delta)]
    minus_theta = [clip(t - c_k * d) for t, d in zip(theta, delta)]
    plus_values, minus_values = values_at(cfg, plus_theta), values_at(cfg, minus_theta)
    same = [p.name for p in cfg.params if plus_values[p.name] == minus_values[p.name]]
    if same:
        raise ConfigError(f"iteration {k}: the plus and minus values of {same} round to the same integer, so the "
                          "perturbation would measure nothing; widen the radius or c")
    # The keys whose plus or minus side hit the edge of production +/- radius this iteration: their perturbation is
    # one-sided, so the pair is still distinct but the gradient of that key is biased. Recorded with the actual pair in
    # every iteration_start record, so saturation is read from the run, not inferred from a preview.
    clipped = [p.name for p, t, d in zip(cfg.params, theta, delta) if abs(t + c_k * d) > 1.0 or abs(t - c_k * d) > 1.0]
    return {"k": k, "a_k": a_k, "c_k": c_k, "delta": delta, "plus_values": plus_values, "minus_values": minus_values,
            "clipped": clipped, "match_seed": (cfg.seed * 1_000_003 + k) % (2 ** 31 - 1)}


def next_theta(cfg: Config, theta: Sequence[float], plan: Dict[str, Any], diff_elo: float) -> List[float]:
    """theta + a_k * (y+ - y-) / separation, with the separation of the integer values actually applied."""
    out = []
    for p, t in zip(cfg.params, theta):
        separation = (plan["plus_values"][p.name] - plan["minus_values"][p.name]) / p.radius
        out.append(clip(t + plan["a_k"] * diff_elo / separation))
    return out


def final_theta(cfg: Config, thetas: Sequence[Sequence[float]]) -> List[float]:
    """Mean of the iterates after the first (1 - tail_fraction) of the planned iterations, else the last one."""
    keep_from = int(cfg.iterations * (1.0 - cfg.tail_fraction))
    tail = [t for k, t in enumerate(thetas, start=1) if k > keep_from]
    if not tail:
        return list(thetas[-1])
    return [sum(t[i] for t in tail) / len(tail) for i in range(len(cfg.params))]


# ----------------------------------------------------------------------------------------------------------------
# The log
# ----------------------------------------------------------------------------------------------------------------

class RunLog:
    """Append-only JSON lines. One fsynced write per record; nothing already written is ever rewritten."""

    def __init__(self, path: Path):
        self.path = path

    def records(self) -> List[Dict[str, Any]]:
        if not self.path.is_file():
            return []
        out = []
        for number, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ConfigError(f"{self.path.name} line {number} is not valid JSON: the log cannot be trusted") from error
            if record.get("seq") != number:
                raise ConfigError(f"{self.path.name} line {number} has seq {record.get('seq')}: a record is missing or repeated")
            out.append(record)
        return out

    def append(self, event: str, **fields: Any) -> Dict[str, Any]:
        record = {"seq": len(self.records()) + 1, "event": event, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  **fields}
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, (json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        return record


@dataclass
class State:
    start: Optional[Dict[str, Any]]
    thetas: List[List[float]]  # theta after each iteration that ended, in order
    counted: int
    discarded: int
    discards: Dict[int, int]  # discards per iteration number
    dangling: Optional[Dict[str, Any]]  # an iteration_start with no end and no discard
    ended: Optional[Dict[str, Any]]

    @property
    def charged(self) -> int:
        return self.counted + self.discarded


def read_state(records: Sequence[Dict[str, Any]]) -> State:
    s = State(None, [], 0, 0, {}, None, None)
    for r in records:
        event = r["event"]
        if event == "run_start":
            if s.start is not None:
                raise ConfigError("the log has two run_start records")
            s.start = r
        elif event == "iteration_start":
            if s.dangling is not None or r["k"] != len(s.thetas) + 1:
                raise ConfigError(f"iteration_start {r['k']} does not follow the log")
            s.dangling = r
        elif event == "iteration_end":
            if s.dangling is None or s.dangling["k"] != r["k"]:
                raise ConfigError(f"iteration_end {r['k']} has no matching start")
            s.dangling = None
            s.thetas.append(r["theta_after"])
            s.counted += r["games"]
        elif event == "iteration_discarded":
            if s.dangling is None or s.dangling["k"] != r["k"]:
                raise ConfigError(f"iteration_discarded {r['k']} has no matching start")
            s.dangling = None
            s.discarded += r["games_charged"]
            s.discards[r["k"]] = s.discards.get(r["k"], 0) + 1
        elif event == "run_end":
            s.ended = r
    return s


# ----------------------------------------------------------------------------------------------------------------
# Playing
# ----------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Outcome:
    wins: int
    losses: int
    draws: int
    time_forfeits: int
    pairs: int
    files: Dict[str, str]  # run-directory-relative names of the archived artifacts
    illegal_moves: int = 0


PlayMatch = Callable[[Path, Dict[str, int], Dict[str, int], int, int], Outcome]
_FORFEIT = re.compile(r"^Finished game \d+ \(.*\): \S+ \{(White|Black) loses on time\}$", re.M)
_ILLEGAL = re.compile(r"^Finished game \d+ \(.*\): \S+ \{(White|Black) makes an illegal move.*\}$", re.M)
_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|/)[^\s'\"]+")


def scrub(text: str, limit: int = 300) -> str:
    return _PATH.sub("<path>", text).strip()[-limit:]


def write_overrides(path: Path, cfg: Config, values: Dict[str, int]) -> None:
    path.write_text("".join(f"{p.name}={values[p.name]}\n" for p in cfg.params), encoding="utf-8")


def match_command(cfg: Config, jar: str, book: str, games: int, seed: int, folder: Path, new_file: Path, old_file: Path,
                  postprocess: bool) -> List[str]:
    return ([sys.executable, "-I", str(Path(fcm.__file__).resolve()), "--new", jar, "--old", jar, "--games", str(games),
            "--seed", str(seed), "--tc", cfg.tc, "--concurrency", str(cfg.concurrency), "--openings-file", book,
            "--new-option", f"Hash={cfg.hash_mb}", "--old-option", f"Hash={cfg.hash_mb}",
            "--log-path", str(folder / "match.log"), "--pgn-path", str(folder / "match.pgn"),
            "--provenance-path", str(folder / "provenance.json"), "--new-param-overrides", str(new_file),
            "--old-param-overrides", str(old_file)] + ([] if postprocess else ["--no-postprocess"])
            + (["--resign-twosided"] if cfg.resign_twosided else []))


def fixed_count_player(cfg: Config, jar: str, book: str, run_dir: Path, shared_file: bool = False,
                       postprocess: bool = False) -> PlayMatch:
    """The real match: tools/fixed_count_match.py with one parameter file per side, then an independent validation.
    With `shared_file` both sides get the very same file (the null match: nothing may differ between the sides), and the
    argument manifest the launcher prepares is compared side against side before the match is allowed to start; the match
    itself then runs against that manifest. `postprocess` keeps the light PGN pass of the launcher (the evidence matches
    use it, the iterations of a loop do not)."""

    def play(folder: Path, plus: Dict[str, int], minus: Dict[str, int], games: int, seed: int) -> Outcome:
        folder.mkdir(parents=True, exist_ok=True)
        new_file, old_file = folder / "plus.txt", folder / "minus.txt"
        write_overrides(new_file, cfg, plus)
        if shared_file:
            old_file = new_file
        else:
            write_overrides(old_file, cfg, minus)
        command = match_command(cfg, jar, book, games, seed, folder, new_file, old_file, postprocess)
        if shared_file:
            manifest = folder / "arguments.json"
            prepared = subprocess.run(command + ["--prepare-only", "--argument-manifest-path", str(manifest)], capture_output=True, text=True)
            if prepared.returncode != 0:
                raise MatchInvalid("the launcher could not prepare the null match: " + scrub(prepared.stderr or prepared.stdout))
            arguments = json.loads(manifest.read_text(encoding="utf-8"))["Arguments"]
            segments = fcm.engine_segments(arguments)
            differences = tq.engine_args_differences([arguments[i] for i in segments[0]], [arguments[i] for i in segments[1]])
            if differences:
                raise ConfigError("the two sides of the null match differ: " + "; ".join(differences))
            command += ["--expected-argument-manifest-path", str(manifest)]
        done = subprocess.run(command, capture_output=True, text=True)
        if done.returncode != 0:
            raise MatchInvalid(f"the launcher exited with {done.returncode}: " + scrub(done.stderr or done.stdout))
        verdict = mv.classify_files(str(folder / "match.log"), str(folder / "match.pgn"), games, max_unterminated=cfg.concurrency)
        try:
            counts = tq.from_validated(verdict, games, "NEW")
        except tq.NotValidEvidence as error:
            raise MatchInvalid(scrub(str(error))) from error
        if verdict.state != mv.COMPLETE_CAP or verdict.complete_pairs * 2 != games or verdict.orphan_openings:
            raise MatchInvalid(f"{verdict.state}: {verdict.complete_pairs} complete opening pairs for {games} games")
        text = (folder / "match.log").read_text(encoding="utf-8", errors="replace")
        files = {name: str((folder / name).relative_to(run_dir)).replace(os.sep, "/")
                 for name in ("match.log", "match.pgn", "provenance.json", "plus.txt", "minus.txt") if (folder / name).is_file()}
        return Outcome(counts.wins, counts.losses, counts.draws, len(_FORFEIT.findall(text)), verdict.complete_pairs, files,
                       len(_ILLEGAL.findall(text)))

    return play


def sha256_file(path: str) -> str:
    return fcm.sprt_linux.file_sha256(Path(path))


def lock(path: Path):
    """An exclusive lock for the life of the process, so two loops cannot append to one log."""
    handle = open(str(path) + ".lock", "a")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        handle.close()
        raise ConfigError("another process holds this run's log") from error
    return handle


def preflight_ranges(cfg: Config, jar: str, book: str, run_dir: Path) -> None:
    """Before the first game, has the engine itself accept both bounds of every parameter (production -/+ radius). The
    engine's declared minimum and maximum are not published over UCI, so the engine is asked the way the launcher asks it:
    one side gets every lower bound and the other every upper bound as its `--param-overrides` file, and the echo check of
    `fixed_count_match.verify_param_overrides` refuses the run if either side is rejected, ignored or echoed differently.
    A range that the engine would refuse for some iteration therefore fails here, before any game or log record."""
    number = 1
    while (run_dir / f"preflight-{number}").exists():  # one folder per call, never overwritten
        number += 1
    folder = run_dir / f"preflight-{number}"
    folder.mkdir(parents=True)
    low = {p.name: p.production - p.radius for p in cfg.params}
    high = {p.name: p.production + p.radius for p in cfg.params}
    low_file, high_file, manifest = folder / "low.txt", folder / "high.txt", folder / "arguments.json"
    write_overrides(low_file, cfg, low)
    write_overrides(high_file, cfg, high)
    command = match_command(cfg, jar, book, 2, 1, folder, low_file, high_file, False) + ["--prepare-only", "--argument-manifest-path", str(manifest)]
    prepared = subprocess.run(command, capture_output=True, text=True)
    if prepared.returncode != 0:
        raise ConfigError("the launcher could not prepare the range check: " + scrub(prepared.stderr or prepared.stdout))
    arguments = json.loads(manifest.read_text(encoding="utf-8"))["Arguments"]
    try:
        fcm.verify_param_overrides(arguments, {0: str(low_file), 1: str(high_file)})
    except fcm.LauncherError as error:
        raise ConfigError("the engine does not accept the configured parameter range (production -/+ radius): " + scrub(str(error))) from error


def run_loop(cfg: Config, run_dir: Path, play: PlayMatch, jar: str, book: str, resume: bool, say: Callable[[str], None] = print,
             preflight: Optional[Callable[[], None]] = None) -> int:
    run_dir.mkdir(parents=True, exist_ok=True)
    log = RunLog(run_dir / LOG_NAME)
    handle = lock(log.path)
    try:
        return _run_locked(cfg, run_dir, log, play, jar, book, resume, say, preflight)
    finally:
        handle.close()


def _run_locked(cfg, run_dir, log, play, jar, book, resume, say, preflight=None) -> int:
    identity = {"config_sha256": cfg.sha256, "jar": {"name": Path(jar).name, "sha256": sha256_file(jar)},
                "openings": {"name": Path(book).name, "sha256": sha256_file(book)}}
    records = log.records()
    state = read_state(records)
    if preflight is not None and (state.start is None or state.ended is None):
        preflight()  # before run_start, so a range the engine refuses leaves no log behind
    if state.start is None:
        if records:
            raise ConfigError("the log has records but no run_start")
        log.append("run_start", schema=SCHEMA, config=cfg.canonical, iterations=cfg.iterations, **identity)
        state = read_state(log.records())
    else:
        if not resume:
            raise ConfigError("the run directory already has a log; pass --resume to continue it")
        for key, value in identity.items():
            if state.start[key] != value:
                raise ConfigError(f"{key} differs from the run being resumed: refusing to continue a different run")
        if state.ended is not None:
            say(f"The run already ended: {state.ended['games_counted']} games counted, {state.ended['games_discarded']} discarded.")
            return 0
        if state.dangling is not None:
            log.append("iteration_discarded", k=state.dangling["k"], reason="interrupted before a result was recorded",
                       games_charged=cfg.games_per_iteration, attempt=state.dangling["attempt"])
            state = read_state(log.records())
    theta = state.thetas[-1] if state.thetas else cfg.theta_of(cfg.start)
    while len(state.thetas) < cfg.iterations:
        k = len(state.thetas) + 1
        if state.charged + cfg.games_per_iteration > cfg.budget_games:
            say(f"The budget leaves no room for iteration {k}.")
            break
        try:
            plan = plan_iteration(cfg, k, theta)
        except ConfigError as error:
            # Not reachable after the range preflight and the radius check, but if it ever happens the run ends on the
            # record instead of leaving a log with no end.
            final = final_theta(cfg, state.thetas) if state.thetas else cfg.theta_of(cfg.start)
            log.append("run_end", complete=False, reason=str(error), iterations=len(state.thetas), games_counted=state.counted,
                       games_discarded=state.discarded, games_unspent=cfg.budget_games - state.charged, final_theta=final,
                       final_values=values_at(cfg, final))
            raise
        attempt = state.discards.get(k, 0) + 1
        folder = run_dir / f"iter-{k:04d}-attempt-{attempt}"
        log.append("iteration_start", attempt=attempt, theta=theta, charged_before=state.charged,
                   games_requested=cfg.games_per_iteration, folder=folder.name, **plan)
        try:
            out = play(folder, plan["plus_values"], plan["minus_values"], cfg.games_per_iteration, plan["match_seed"])
        except MatchInvalid as error:
            log.append("iteration_discarded", k=k, attempt=attempt, reason=str(error), games_charged=cfg.games_per_iteration)
            say(f"Iteration {k} discarded and the run stopped: {error}")
            return STOPPED_ON_DISCARD
        if out.illegal_moves > 0 or out.time_forfeits > cfg.max_time_forfeits:
            # match_validation classes these games as finished, so they are results of the match, but an engine that
            # loses on time or plays an illegal move under a parameter vector is not measured by the game result.
            reason = (f"abnormal game ends: {out.illegal_moves} illegal move(s) (none allowed) and {out.time_forfeits} time "
                      f"forfeit(s) (at most {cfg.max_time_forfeits} allowed per iteration)")
            log.append("iteration_discarded", k=k, attempt=attempt, reason=reason, games_charged=cfg.games_per_iteration,
                       time_forfeits=out.time_forfeits, illegal_moves=out.illegal_moves, files=out.files)
            say(f"Iteration {k} discarded and the run stopped: {reason}")
            return STOPPED_ON_DISCARD
        diff = measured_elo(out.wins, out.losses, out.draws)
        theta = next_theta(cfg, theta, plan, diff)
        log.append("iteration_end", k=k, attempt=attempt, games=out.wins + out.losses + out.draws, wins=out.wins,
                   losses=out.losses, draws=out.draws, time_forfeits=out.time_forfeits, illegal_moves=out.illegal_moves,
                   pairs=out.pairs, diff_elo=diff,
                   theta_after=theta, files=out.files)
        state = read_state(log.records())
        say(f"Iteration {k}/{cfg.iterations}: {out.wins}-{out.losses}-{out.draws} for plus, diff {diff:+.1f} Elo")
    final = final_theta(cfg, state.thetas) if state.thetas else cfg.theta_of(cfg.start)
    state = read_state(log.records())
    if state.counted + state.discarded > cfg.budget_games:
        raise ConfigError("the budget was exceeded")  # unreachable by construction, checked once more at the end
    log.append("run_end", complete=len(state.thetas) == cfg.iterations, iterations=len(state.thetas), games_counted=state.counted,
               games_discarded=state.discarded, games_unspent=cfg.budget_games - state.charged, final_theta=final,
               final_values=values_at(cfg, final))
    return 0


def summary(run_dir: Path) -> str:
    records = RunLog(run_dir / LOG_NAME).records()
    s = read_state(records)
    if s.start is None:
        return "no run"
    cfg = load_config(s.start["config"])
    lines = [f"iterations ended {len(s.thetas)}/{cfg.iterations}, games counted {s.counted}, discarded {s.discarded}, "
             f"budget {cfg.budget_games}, unspent {cfg.budget_games - s.charged}",
             f"time forfeits in counted iterations: {sum(r.get('time_forfeits', 0) for r in records if r['event'] == 'iteration_end')}, "
             f"illegal moves in counted iterations: {sum(r.get('illegal_moves', 0) for r in records if r['event'] == 'iteration_end')}"]
    if s.dangling:
        lines.append(f"iteration {s.dangling['k']} started and has no result (resume turns it into a discard)")
    end = s.ended
    if end:
        lines.append(f"final values {end['final_values']}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------------------------------------------

def vector(cfg: Config, run_dir: Path, kind: str) -> Dict[str, int]:
    if kind == "production":
        return {p.name: p.production for p in cfg.params}
    if kind == "start":
        return {p.name: cfg.start.get(p.name, p.production) for p in cfg.params}
    if kind == "final":
        end = read_state(RunLog(run_dir / LOG_NAME).records()).ended
        if end is None:
            raise ConfigError("the run has no run_end, so it has no final vector")
        return dict(end["final_values"])
    raise ConfigError(f"unknown vector kind {kind!r} (production, start or final)")


def command_match(args: argparse.Namespace, cfg: Config, run_dir: Path) -> int:
    """One archived match between two vectors through the loop's own path (parameter files, echo check, openings, colours).
    A null match gives both sides the same file, and the arguments of the two sides are compared before anything is played."""
    new, old = vector(cfg, run_dir, args.new), vector(cfg, run_dir, args.old)
    folder = run_dir / args.label
    if folder.exists():
        raise ConfigError(f"{args.label} already exists in the run directory: a match is never overwritten")
    play = fixed_count_player(cfg, args.jar, args.openings_file, run_dir, shared_file=args.new == args.old, postprocess=True)
    try:
        out = play(folder, new, old, args.games, args.seed)
    except MatchInvalid as error:
        print(f"NOT VALID EVIDENCE: {error}")
        return STOPPED_ON_DISCARD
    print(f"{args.label}: NEW {out.wins}-{out.losses}-{out.draws} against OLD over {args.games} games "
          f"({out.time_forfeits} time forfeits and {out.illegal_moves} illegal moves, counted as results here); archived in {args.label}/")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("run", "match", "summary"):
        s = sub.add_parser(name)
        s.add_argument("--run-dir", required=True)
        if name != "summary":
            s.add_argument("--config", required=True)
            s.add_argument("--jar", required=True)
            s.add_argument("--openings-file", required=True)
        if name == "run":
            s.add_argument("--resume", action="store_true")
        if name == "match":
            s.add_argument("--label", required=True)
            s.add_argument("--games", type=int, required=True)
            s.add_argument("--seed", type=int, required=True)
            s.add_argument("--new", required=True)
            s.add_argument("--old", required=True)
    args = p.parse_args(argv)
    run_dir = Path(args.run_dir)
    try:
        if args.command == "summary":
            print(summary(run_dir))
            return 0
        cfg = load_config(json.loads(Path(args.config).read_text(encoding="utf-8")))
        for label, path in (("jar", args.jar), ("openings file", args.openings_file)):
            if not Path(path).is_file():
                raise ConfigError(f"{label} not found: {path}")
        if args.command == "match":
            return command_match(args, cfg, run_dir)
        return run_loop(cfg, run_dir, fixed_count_player(cfg, args.jar, args.openings_file, run_dir), args.jar,
                        args.openings_file, args.resume,
                        preflight=lambda: preflight_ranges(cfg, args.jar, args.openings_file, run_dir))
    except ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
