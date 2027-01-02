#!/usr/bin/env python3
"""Linux/WSL launcher for the same cutechess-cli SPRT that tools/sprt.ps1 runs.

Why it exists: sprt.ps1 builds `bin\\java.exe`, documents `cutechess-cli.exe` and carries Windows
PowerShell 5.1 workarounds, so it cannot run under WSL as it stands. The 2026-11-23 addendum to
docs/engineering/investigations/2026-07-17-sprt-throughput-investigation.md proposed a separate
small launcher that emits the same cutechess argument manifest instead of editing the Windows one.
This is that launcher. Frozen experiment manifests and preregistrations retain their recorded launcher identities.

What is the same as sprt.ps1 (and tested against it, see tools/tests/test_sprt_linux.py): the
cutechess argument array token for token (engine groups, `-each tc`, `-games`, `-repeat`,
`-recover`, resign/draw adjudication, the `-sprt` group, concurrency, `-ratinginterval`, `-pgnout`,
the `-openings` group), the `{Executable, Arguments}` argument manifest, `--prepare-only`,
`--expected-argument-manifest-path` (refuse to launch if the arguments differ), the log/PGN path
rules, and the exit-code handling. Numbers are formatted the way PowerShell prints them (15 significant digits).

Scope of the equivalence: literal paths (sprt.ps1's `Resolve-Path` also expands wildcards in `-New`
and `-Old`; this launcher does not, and fails with "JAR not found"), and numbers with |x| < 1e15.

What differs, on purpose:
- It fails closed on a missing opening book even when no book was named: no `tools/noob_3moves.epd`
  and no `--openings-file` is an error unless `--allow-startpos` is given. sprt.ps1 silently
  plays from the initial position in that case (tracked as a deferred item on #273).
- After a run it decides completion from the log and PGN with tools/match_validation.py and refuses to print
  `SPRT complete` for an interrupted or inconsistent run, because Cute Chess exits 0 under `-recover` even when
  its engines are killed (#296, #319). A non-zero Cute Chess exit is a failure on its own. sprt.ps1 does the same.
- `--seed N` is an opt-in `-srand N`, absent from the arguments by default, recorded in the provenance when given.
- `--min-games` is accepted and only changes the default game cap, exactly like sprt.ps1, where it
  is not enforced as a minimum either.
- The informational White/Black colour-balance printout is not reproduced. It never affects
  stopping.
- It can write a provenance record (`--provenance-path`), see `build_provenance`. The record says
  `authoritative: true` only when the launcher itself runs on native Windows (not under WSL), the
  platform CLAUDE.md section 6 requires for deciding runs, as `fixed_count_match.py` and
  `external_match.py` already decide. Run under Linux or WSL it says `authoritative: false`: a
  qualified WSL2 run is recorded as "WSL, qualified" under the controls of CLAUDE.md section 6,
  and nothing here changes that policy.

It launches no games unless it is run without `--prepare-only`. Importing it has no effect;
`main()` runs only when this file is executed.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import math
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_BOOK = SCRIPT_DIR / "noob_3moves.epd"
PROVENANCE_SCHEMA = "sprt-linux-provenance/1"
AUTHORITATIVE_REASON = (
    "The Linux/WSL launcher is not qualified for authoritative SPRTs. Qualification is the staged "
    "protocol in the 2026-11-23 addendum to docs/engineering/investigations/"
    "2026-07-17-sprt-throughput-investigation.md. Use native Windows for any deciding result."
)
NATIVE_WINDOWS_REASON = "Native Windows, the platform CLAUDE.md section 6 requires for deciding runs."


class LauncherError(Exception):
    """A refusal that should end the run with a message and a non-zero exit status."""


def ps_number(value: float) -> str:
    """A double as PowerShell prints it in a string: 15 significant digits (.NET "G15"), integral
    values without a decimal point, and an upper-case exponent with at least two digits. Checked
    against pwsh 7 on the CI runner: `0.05 / 3` prints `0.0166666666666667`, not the shortest
    round-trip form. Supported range |x| < 1e15: that is the first magnitude where the exponent
    form starts, and no SPRT parameter is anywhere near it, so larger values are refused instead of
    relying on an unverified boundary."""
    value = float(value)
    if not math.isfinite(value):
        raise LauncherError(f"not a finite number: {value}")
    if abs(value) >= 1e15:
        raise LauncherError(f"number outside the supported range (|x| < 1e15): {value}")
    return format(value, ".15g").replace("e", "E")


def java_command(env: Mapping[str, str]) -> str:
    """Same precedence as sprt.ps1 (JAVA, then JAVA_HOME, then `java` on PATH) with the Linux layout."""
    if env.get("JAVA"):
        return os.path.join(env["JAVA"], "bin", "java")
    if env.get("JAVA_HOME"):
        return os.path.join(env["JAVA_HOME"], "bin", "java")
    return "java"


def max_games_for(max_games: int, min_games: int) -> int:
    """sprt.ps1: MaxGames if given, else max(MinGames, 20000) if MinGames is given, else 20000."""
    if max_games > 0:
        return max_games
    if min_games > 0:
        return max(min_games, 20000)
    return 20000


def check_jvm_args(jvm_args: Sequence[str]) -> Sequence[str]:
    """Only `-Dname=value` system properties are accepted, so a typo cannot become a different JVM flag. The name and
    the value must be non-empty and nothing may be whitespace. sprt.ps1 applies the same rule."""
    for a in jvm_args:
        if not re.fullmatch(r"-D[^=\s]+=\S+", a):
            raise LauncherError("A JVM argument must be a -Dname=value system property with a non-empty name and "
                                f"value and no whitespace, got {a!r}.")
    return jvm_args


def engine_segments(cc_args: Sequence[str]) -> List[range]:
    """The index range of each `-engine` group of the argument array (the tokens up to the next option that starts with `-`;
    `arg=-jar` starts with `arg=` and so stays inside its group)."""
    out = []
    for start in [i for i, token in enumerate(cc_args) if token == "-engine"]:
        end = start + 1
        while end < len(cc_args) and not cc_args[end].startswith("-"):
            end += 1
        out.append(range(start, end))
    return out


PARAM_ECHO = re.compile(r"^info string param-overrides applied: \{(.*)\}$")


def read_overrides(path: str) -> Dict[str, int]:
    """KEY=VALUE lines of an override file, as the engine reads them (blank lines and `#` comments skipped)."""
    out: Dict[str, int] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            out[key.strip()] = int(value.strip())
    return out


def verify_param_overrides(cc_args: Sequence[str], files: Mapping[int, str], timeout: float = 60.0) -> Dict[str, Any]:
    """Starts each side's engine command exactly as Cute Chess will (taken from `cc_args`), lets it read its override
    file, and refuses unless the engine echoed exactly the parameters of the file. An engine that rejects a key exits
    non-zero, an engine without the option prints no echo, and a parameter the engine accepts but ignores (the engine
    says so in a WARNING line) is refused as well, like an evaluation parameter for a side that does not play Classical. Searches nothing: the engine gets `uci` and `quit` only."""
    segments = engine_segments(cc_args)
    records: Dict[str, Any] = {}
    for side, path in files.items():
        tokens = [cc_args[i] for i in segments[side]]
        command = [t[4:] for t in tokens if t.startswith("cmd=")] + [t[4:] for t in tokens if t.startswith("arg=")]
        expected = read_overrides(path)
        try:
            done = subprocess.run(command, input="uci\nquit\n", capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise LauncherError(f"The engine of side {side} could not be started to check its parameters: {type(error).__name__}.") from error
        stderr = done.stderr.splitlines()
        if done.returncode != 0:
            raise LauncherError(f"The engine of side {side} exited with {done.returncode} on its parameter file: "
                                f"{(stderr[-1] if stderr else 'no message')[:200]}")
        ignored = [line for line in stderr if "WARNING" in line and "has no effect" in line]
        if ignored:
            raise LauncherError(f"The engine of side {side} accepted but ignores a parameter: {ignored[0][:200]}")
        if (any("evaluation parameters belong to Classical" in line for line in stderr)
                and "option.evaltype=classical" not in [t.casefold() for t in tokens]):
            raise LauncherError(f"The engine of side {side} gets evaluation parameters, which only Classical reads: give it EvalType=Classical.")
        echo = next((m for m in map(PARAM_ECHO.match, (l.strip() for l in stderr)) if m), None)
        if echo is None:
            raise LauncherError(f"The engine of side {side} did not echo its parameters: this jar does not apply --param-overrides.")
        applied = {k.strip(): int(v) for k, _, v in (item.partition("=") for item in echo.group(1).split(",") if item.strip())}
        if applied != expected:
            raise LauncherError(f"The engine of side {side} applied {applied}, the file asks for {expected}.")
        records["new" if side == 0 else "old"] = {"applied": applied, "file_sha256": file_sha256(Path(path))}
    return records


def build_arguments(java: str, new_jar: str, old_jar: str, tc: str, max_games: int, elo0: float,
                    elo1: float, alpha: float, beta: float, concurrency: int, engine_threads: int,
                    new_options: Sequence[str], old_options: Sequence[str], pgn_out: str,
                    openings_file: Optional[str], opening_order: str, seed: Optional[int] = None,
                    new_jvm_args: Sequence[str] = (), old_jvm_args: Sequence[str] = (),
                    resign_twosided: bool = False, new_param_overrides: Optional[str] = None,
                    old_param_overrides: Optional[str] = None, new_engine_dir: Optional[str] = None,
                    old_engine_dir: Optional[str] = None) -> List[str]:
    """The cutechess argument array, in the order sprt.ps1 builds it. `seed` is opt-in (#319): absent by
    default, so the arguments of every existing run are unchanged, and `-srand N` is appended last when given.
    `new_jvm_args` and `old_jvm_args` are opt-in (#412): `-D` system properties placed between
    `--add-modules jdk.incubator.vector` and `-jar`, which is how a search feature is switched off for one side
    (`-Dvex.off=lmr`). Empty by default, so the arguments of every existing run are unchanged.
    `resign_twosided` is opt-in (#403): it appends `twosided=true` to the resign rule, so a game is adjudicated only
    when the winner's score also shows the win, not on the loser's score alone. Off by default, so the arguments of
    every existing run are unchanged.
    The parameter override files are opt-in (#410, here for SPRTs since #480): `arg=--param-overrides arg=FILE` right
    after the jar of their side, which is the engine's startup route for evaluation and search parameters. The path is
    absolute because Cute Chess starts the engine in its own working directory. Absent by default.
    `new_engine_dir` and `old_engine_dir` are opt-in: explicit absolute `dir=PATH` tokens passed to Cute Chess right
    before `proto=uci`, matching `external_match.py`. Absent by default."""
    def engine(name: str, jar: str, options: Sequence[str], jvm_args: Sequence[str], overrides: Optional[str],
               engine_dir: Optional[str]) -> List[str]:
        if engine_dir is not None and not engine_dir.strip():
            raise LauncherError(f"{name} engine working directory cannot be empty.")
        return (["-engine", f"name={name}", f"cmd={java}", "arg=--add-modules",
                 "arg=jdk.incubator.vector"] + [f"arg={a}" for a in check_jvm_args(jvm_args)]
                + ["arg=-jar", f"arg={jar}"]
                + (["arg=--param-overrides", f"arg={os.path.abspath(overrides)}"] if overrides else [])
                + ([f"dir={os.path.abspath(engine_dir)}"] if engine_dir is not None else [])
                + ["proto=uci", f"option.Threads={engine_threads}"]
                + [f"option.{o}" for o in options])

    args = (engine("NEW", new_jar, new_options, new_jvm_args, new_param_overrides, new_engine_dir)
            + engine("OLD", old_jar, old_options, old_jvm_args, old_param_overrides, old_engine_dir))
    args += [
        "-each", f"tc={tc}",
        "-games", str(max_games),
        "-repeat",
        "-recover",
        "-resign", "movecount=5", "score=400", *(["twosided=true"] if resign_twosided else []),
        "-draw", "movenumber=40", "movecount=8", "score=10",
        "-sprt", f"elo0={ps_number(elo0)}", f"elo1={ps_number(elo1)}",
        f"alpha={ps_number(alpha)}", f"beta={ps_number(beta)}",
        "-concurrency", str(concurrency),
        "-ratinginterval", "10",
        "-pgnout", pgn_out,
    ]
    if openings_file:
        args += ["-openings", f"file={openings_file}", "format=epd", f"order={opening_order}", "plies=4"]
    if seed is not None:
        args += ["-srand", str(seed)]
    return args


def load_nnue_preflight():
    # Tests and fixed_count_match.py also load this launcher by absolute path.
    spec = importlib.util.spec_from_file_location("nnue_preflight", SCRIPT_DIR / "nnue_preflight.py")
    if spec is None or spec.loader is None:
        raise LauncherError("tools/nnue_preflight.py is missing.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_match_validation():
    """tools/match_validation.py, loaded by path so this launcher works whether or not tools/ is on sys.path."""
    spec = importlib.util.spec_from_file_location("match_validation", SCRIPT_DIR / "match_validation.py")
    if spec is None or spec.loader is None:
        raise LauncherError("tools/match_validation.py is missing: completion cannot be validated.")
    module = importlib.util.module_from_spec(spec)
    # dataclasses looks its module up in sys.modules, so a module executed without being registered fails at its first
    # @dataclass on Python 3.12+ on Windows (found when the Phase 22 screen finished its games and then crashed here).
    sys.modules["match_validation"] = module
    spec.loader.exec_module(module)
    return module


def run_postprocess(pgn_out: str, jar: str, record: Optional[dict] = None) -> dict:
    """The lightweight PGN pass (tools/sprt_pgn_pipeline.py, mode light) for a run whose verdict is already valid.

    It is a separate fact from the verdict: whatever happens here is returned and recorded as a status, never raised, so a
    broken replay tool cannot turn a valid match into a failed one or hide its evidence. Stockfish and corpus extraction are
    not part of it."""
    try:
        spec = importlib.util.spec_from_file_location("sprt_pgn_pipeline", SCRIPT_DIR / "sprt_pgn_pipeline.py")
        if spec is None or spec.loader is None:
            raise LauncherError("tools/sprt_pgn_pipeline.py is missing")
        module = importlib.util.module_from_spec(spec)
        sys.modules["sprt_pgn_pipeline"] = module
        spec.loader.exec_module(module)
        status = module.postprocess_run(Path(pgn_out), Path(jar))
    except KeyboardInterrupt:  # Ctrl-C ends this pass only; the verdict is already decided and must still be saved
        status = {"schema": "postprocess-status/1", "mode": "light", "ok": False, "error": "interrupted"}
    except Exception as error:  # noqa: BLE001
        # the type only: the message of a failed import or open can carry a host path
        status = {"schema": "postprocess-status/1", "mode": "light", "ok": False, "error": type(error).__name__}
    if record is not None:
        record["postprocess"] = status
    print("Post-processing: " + (f"done ({status.get('output_dir')})" if status["ok"]
                                 else f"FAILED, the match verdict is unaffected ({status['error']})"))
    return status


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def arguments_sha256(arguments: Sequence[str]) -> str:
    """Identity of the exact argument array: SHA-256 of its compact JSON."""
    return hashlib.sha256(json.dumps(list(arguments), separators=(",", ":")).encode("utf-8")).hexdigest()


def first_line_of(command: Sequence[str]) -> Optional[str]:
    """First line a version command prints (java writes to stderr), or None if it cannot run."""
    try:
        done = subprocess.run(list(command), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = (done.stdout + done.stderr).strip().splitlines()
    return lines[0].strip() if lines else None


def read_text(path: str) -> Optional[str]:
    try:
        return Path(path).read_text()
    except OSError:
        return None


def is_wsl(read=read_text, env: Optional[Mapping[str, str]] = None) -> bool:
    env = os.environ if env is None else env
    version = read("/proc/version") or ""
    return "microsoft" in version.lower() or bool(env.get("WSL_DISTRO_NAME"))


def collect_host(read=read_text) -> Dict[str, Any]:
    """Read-only host and VM facts the 2026-11-23 Stage 0 record asks for. Raw text where a parse
    would hide something (pressure files), None where a file does not exist."""
    meminfo = read("/proc/meminfo") or ""

    def meminfo_kb(key: str) -> Optional[int]:
        for line in meminfo.splitlines():
            if line.startswith(key + ":"):
                return int(line.split()[1])
        return None

    return {
        "cpu_count": os.cpu_count(),
        "mem_total_kb": meminfo_kb("MemTotal"),
        "swap_total_kb": meminfo_kb("SwapTotal"),
        "loadavg": (read("/proc/loadavg") or "").strip() or None,
        "pressure_cpu": (read("/proc/pressure/cpu") or "").strip() or None,
        "pressure_memory": (read("/proc/pressure/memory") or "").strip() or None,
    }


def build_provenance(*, launcher_path: Path, new_jar: Path, old_jar: Path, opening_book: Optional[Path],
                     parameters: Dict[str, Any], arguments: Sequence[str], java_line: Optional[str],
                     cutechess_line: Optional[str], host: Dict[str, Any], wsl: bool,
                     launcher_git_commit: Optional[str], started_utc: str) -> Dict[str, Any]:
    """The provenance record. File names and hashes only: no absolute path is recorded (the
    argument manifest, which sprt.ps1 also writes, necessarily has them). Authoritative exactly
    when the launcher runs on native Windows."""
    native_windows = platform.system() == "Windows" and not wsl
    return {
        "schema": PROVENANCE_SCHEMA,
        "authoritative": native_windows,
        "authoritative_reason": NATIVE_WINDOWS_REASON if native_windows else AUTHORITATIVE_REASON,
        "launcher": {"file": launcher_path.name, "sha256": file_sha256(launcher_path),
                     "git_commit": launcher_git_commit},
        "platform": {"system": platform.system(), "release": platform.release(),
                     "machine": platform.machine(), "python": platform.python_version(), "wsl": wsl,
                     "wsl_distro": os.environ.get("WSL_DISTRO_NAME")},
        "java_version_line": java_line,
        "cutechess_version_line": cutechess_line,
        "engines": {"new": {"file": new_jar.name, "sha256": file_sha256(new_jar)},
                    "old": {"file": old_jar.name, "sha256": file_sha256(old_jar)}},
        "opening_book": None if opening_book is None else
        {"file": opening_book.name, "sha256": file_sha256(opening_book)},
        "parameters": parameters,
        "argument_array_sha256": arguments_sha256(arguments),
        "host": host,
        "started_utc": started_utc,
        "finished_utc": None,
        "exit_code": None,
    }


def redact_option(option: str) -> str:
    """`Name=Value` with an absolute-path Value replaced by its file name, so the provenance record
    never carries a local directory layout (an `EvalFile` option naming a local network file, for example)."""
    name, separator, value = option.partition("=")
    looks_absolute = value.startswith(("/", "\\\\")) or (len(value) > 2 and value[1] == ":" and value[2] in "\\/")
    if separator and looks_absolute:
        return f"{name}=<path omitted: {value.replace(chr(92), '/').rsplit('/', 1)[-1]}>"
    return option


def write_json(path: Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_book(openings_file: Optional[str], allow_startpos: bool) -> Optional[str]:
    """Explicit book must exist. With none named, use tools/noob_3moves.epd if present. With
    neither, refuse unless `allow_startpos` (sprt.ps1 would silently play from the start position)."""
    # Same order as sprt.ps1: an empty value is replaced by the default book when that exists, and only
    # then is an explicitly named book required to exist.
    book = openings_file
    if book in (None, "") and DEFAULT_BOOK.is_file():
        book = str(DEFAULT_BOOK)
    if openings_file is not None:
        if not book or not Path(book).is_file():
            raise LauncherError(f"Opening book not found: {openings_file}")
        return book
    if book:
        return book
    if allow_startpos:
        return None
    raise LauncherError("No opening book: tools/noob_3moves.epd is absent and --openings-file was not "
                        "given. Pass --allow-startpos to play every game from the initial position.")


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run a cutechess-cli SPRT between two engine JARs on Linux/WSL.")
    p.add_argument("--new", required=True, help="Candidate engine JAR.")
    p.add_argument("--old", required=True, help="Baseline engine JAR.")
    p.add_argument("--tag", default="sprt")
    p.add_argument("--bonferroni-m", type=int, default=1)
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--beta", type=float, default=0.05)
    p.add_argument("--elo0", type=float, default=0.0)
    p.add_argument("--elo1", type=float, default=10.0)
    p.add_argument("--tc", default="60+0.6")
    p.add_argument("--concurrency", type=int, default=2)
    p.add_argument("--engine-threads", type=int, default=1)
    p.add_argument("--min-games", type=int, default=0, help="Legacy default-cap hint. It never delays an SPRT stop.")
    p.add_argument("--max-games", type=int, default=0)
    p.add_argument("--strict-inputs", action="store_true",
                   help="For registered matches: both sides have to name EvalType, and the preflight always starts both engines.")
    p.add_argument("--openings-file", default=None)
    p.add_argument("--allow-startpos", action="store_true")
    p.add_argument("--opening-order", choices=("random", "sequential"), default="random")
    p.add_argument("--seed", type=int, default=None,
                   help="Opt-in: pass -srand N so the opening order can be replayed. Recorded in the provenance.")
    p.add_argument("--new-option", action="append", default=[], metavar="NAME=VALUE")
    p.add_argument("--old-option", action="append", default=[], metavar="NAME=VALUE")
    p.add_argument("--new-engine-dir", default=None, metavar="DIR",
                   help="Opt-in: explicit working directory passed to Cute Chess as dir= for the NEW engine.")
    p.add_argument("--old-engine-dir", default=None, metavar="DIR",
                   help="Opt-in: explicit working directory passed to Cute Chess as dir= for the OLD engine.")
    p.add_argument("--new-jvm-arg", action="append", default=[], metavar="-DNAME=VALUE",
                   help="Opt-in: a -D system property for the NEW engine JVM only, e.g. -Dvex.off=lmr (#412).")
    p.add_argument("--old-jvm-arg", action="append", default=[], metavar="-DNAME=VALUE",
                   help="Opt-in: a -D system property for the OLD engine JVM only.")
    p.add_argument("--resign-twosided", action="store_true",
                   help="Opt-in (#403): two-sided resign adjudication, twosided=true. Off by default.")
    p.add_argument("--new-param-overrides", default="", metavar="FILE",
                   help="Opt-in (#480): a KEY=VALUE parameter file for the candidate only (--param-overrides of the engine). "
                        "The launch is refused unless the engine echoes exactly these parameters.")
    p.add_argument("--old-param-overrides", default="", metavar="FILE", help="Opt-in: the same for the baseline.")
    for side in ("new", "old"):
        p.add_argument(f"--{side}-nnue-uuid", default="")
        p.add_argument(f"--{side}-nnue-sha256", default="")
    p.add_argument("--log-path", default="")
    p.add_argument("--pgn-path", default="")
    p.add_argument("--prepare-only", action="store_true")
    p.add_argument("--argument-manifest-path", default="")
    p.add_argument("--expected-argument-manifest-path", default="")
    p.add_argument("--provenance-path", default="")
    return p.parse_args(argv)


def locate_cutechess(env: Mapping[str, str]) -> str:
    candidate = env.get("CUTECHESS") or shutil.which("cutechess-cli")
    if not candidate or not os.path.exists(candidate):
        raise LauncherError("cutechess-cli not found. Set CUTECHESS or put cutechess-cli on PATH.")
    return candidate


def run(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> int:
    args = parse_args(argv)
    env = dict(os.environ if env is None else env)

    cutechess = locate_cutechess(env)
    java = java_command(env)
    for label, jar in (("New", args.new), ("Old", args.old)):
        if not Path(jar).is_file():
            raise LauncherError(f"{label} engine JAR not found: {jar}")
    new_jar, old_jar = os.path.abspath(args.new), os.path.abspath(args.old)

    alpha, beta = args.alpha / args.bonferroni_m, args.beta / args.bonferroni_m
    book = resolve_book(args.openings_file, args.allow_startpos)

    if bool(args.log_path) != bool(args.pgn_path):
        raise LauncherError("--log-path and --pgn-path must be supplied together.")
    if args.log_path:
        pgn_out, log_out = os.path.abspath(args.pgn_path), os.path.abspath(args.log_path)
        if pgn_out == log_out:
            raise LauncherError("--log-path and --pgn-path must be different files.")
        for output in (pgn_out, log_out):
            Path(output).parent.mkdir(parents=True, exist_ok=True)
    else:
        results = SCRIPT_DIR / "results"
        results.mkdir(exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        pgn_out, log_out = str(results / f"sprt_{args.tag}_{stamp}.pgn"), str(results / f"sprt_{args.tag}_{stamp}.log")

    def resolve_engine_dir(label: str, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if not value.strip():
            raise LauncherError(f"{label} engine working directory cannot be empty.")
        resolved = os.path.abspath(value)
        if not Path(resolved).is_dir():
            raise LauncherError(f"{label} engine working directory not found: {value}")
        return resolved

    new_engine_dir = resolve_engine_dir("New", args.new_engine_dir)
    old_engine_dir = resolve_engine_dir("Old", args.old_engine_dir)
    max_games = max_games_for(args.max_games, args.min_games)
    cc_args = build_arguments(java, new_jar, old_jar, args.tc, max_games, args.elo0, args.elo1, alpha, beta,
                              args.concurrency, args.engine_threads, args.new_option, args.old_option,
                              pgn_out, book, args.opening_order, args.seed, args.new_jvm_arg, args.old_jvm_arg,
                              resign_twosided=args.resign_twosided,
                              new_param_overrides=args.new_param_overrides or None,
                              old_param_overrides=args.old_param_overrides or None,
                              new_engine_dir=new_engine_dir, old_engine_dir=old_engine_dir)

    if args.prepare_only and not args.argument_manifest_path:
        raise LauncherError("--prepare-only requires --argument-manifest-path.")
    override_files = {side: path for side, path in ((0, args.new_param_overrides), (1, args.old_param_overrides)) if path}
    for path in override_files.values():
        if not Path(path).is_file():
            raise LauncherError(f"Parameter override file not found: {path}")
    manifest: Dict[str, Any] = {"Executable": os.path.abspath(cutechess), "Arguments": cc_args}
    if override_files:
        # Only when overrides are used, so the manifest of every other run keeps its exact form. The argument array names
        # the files by path; their hashes make a changed file under the same path a refused launch.
        manifest["ParamOverrides"] = {("new" if side == 0 else "old"): file_sha256(Path(path))
                                      for side, path in override_files.items()}
    if args.expected_argument_manifest_path:
        expected = json.loads(Path(args.expected_argument_manifest_path).read_text(encoding="utf-8-sig"))
        if expected.get("Executable") != manifest["Executable"] or list(expected.get("Arguments", [])) != cc_args:
            raise LauncherError("Actual Cute Chess arguments differ from the prepared manifest.")
        if expected.get("ParamOverrides") != manifest.get("ParamOverrides"):
            raise LauncherError("The parameter override files differ from the prepared manifest.")
    override_records = verify_param_overrides(cc_args, override_files) if override_files else {}
    preflight = load_nnue_preflight()
    try:
        pins = preflight.match_pins(args)
        evaluator_options = [option.casefold() for option in args.new_option + args.old_option]
        verify_evaluator = (any(uuid or sha for uuid, sha in pins.values())
                            or any(option.partition("=")[0].strip() in {"evaltype", "evalfile", "strictnnue"}
                                   and option != "evaltype=classical" for option in evaluator_options))
        if args.strict_inputs:
            preflight.require_named(args.new_option, args.old_option)
        # One side alone naming Classical is checked as well: the other jar may start with NNUE.
        named = [preflight.names_evaluator(options) for options in (args.new_option, args.old_option)]
        verify_evaluator = verify_evaluator or args.strict_inputs or named[0] != named[1]
        if not any(named):
            print(preflight.UNNAMED_EVALUATOR, file=sys.stderr)
        nnue_records = preflight.verify_match(cc_args, pins) if verify_evaluator else {}
        if nnue_records:
            args.provenance_path = args.provenance_path or log_out + ".provenance.json"
            preflight.refuse_match_aliases(
                cc_args,
                outputs={"log": log_out, "PGN": pgn_out, "argument manifest": args.argument_manifest_path,
                         "provenance": args.provenance_path},
                inputs={"Cute Chess executable": cutechess, "opening book": book, "launcher": __file__,
                        "completion validator": str(SCRIPT_DIR / "match_validation.py"),
                        "expected argument manifest": args.expected_argument_manifest_path},
            )
    except preflight.PreflightError as error:
        raise LauncherError(str(error)) from error
    if args.argument_manifest_path:
        write_json(Path(args.argument_manifest_path), manifest)

    wsl = is_wsl(env=env)
    print(f"SPRT: new vs old  ELO0={ps_number(args.elo0)} ELO1={ps_number(args.elo1)} alpha={ps_number(alpha)} "
          f"beta={ps_number(beta)}  TC={args.tc}  concurrency={args.concurrency}  threads/engine={args.engine_threads}"
          f"  maxGames={max_games}")
    print(f"NEW : {new_jar}\nOLD : {old_jar}\nPGN : {pgn_out}\nLOG : {log_out}")
    print(f"Opening book: {book if book else '(none)'}")
    if wsl:
        print("WSL detected: this launcher is not qualified for authoritative SPRTs; treat the result as exploratory.")
    print()

    provenance = None
    if args.provenance_path:
        parameters = {"tc": args.tc, "concurrency": args.concurrency, "engine_threads": args.engine_threads,
                      "elo0": args.elo0, "elo1": args.elo1, "alpha": alpha, "beta": beta, "max_games": max_games,
                      "opening_order": args.opening_order,
                      **({"seed": args.seed} if args.seed is not None else {}),
                      **({"new_jvm_args": args.new_jvm_arg} if args.new_jvm_arg else {}),
                      **({"old_jvm_args": args.old_jvm_arg} if args.old_jvm_arg else {}),
                      **({"new_engine_dir": redact_option(f"dir={new_engine_dir}").partition("=")[2]} if new_engine_dir else {}),
                      **({"old_engine_dir": redact_option(f"dir={old_engine_dir}").partition("=")[2]} if old_engine_dir else {}),
                      "new_options": [redact_option(o) for o in args.new_option],
                      "old_options": [redact_option(o) for o in args.old_option]}
        provenance = build_provenance(
            launcher_path=Path(__file__).resolve(), new_jar=Path(new_jar), old_jar=Path(old_jar),
            opening_book=None if book is None else Path(book), parameters=parameters, arguments=cc_args,
            java_line=first_line_of([java, "-version"]), cutechess_line=first_line_of([cutechess, "--version"]),
            host=collect_host(), wsl=wsl,
            launcher_git_commit=first_line_of(["git", "-C", str(SCRIPT_DIR), "rev-parse", "HEAD"]),
            started_utc=utc_now())
        if nnue_records:
            provenance["nnue_preflight"] = nnue_records
        if override_records:
            provenance["param_overrides"] = override_records
        if args.resign_twosided:
            provenance["parameters"]["resign_twosided"] = True
        write_json(Path(args.provenance_path), provenance)

    try:
        preflight.recheck_match(nnue_records, cc_args)
    except preflight.PreflightError as error:
        raise LauncherError(str(error)) from error

    if args.prepare_only:
        return 0

    stop: Dict[str, Any] = {}
    exit_code = stream_cutechess(cutechess, cc_args, log_out, stop)
    if provenance is not None:
        provenance["finished_utc"] = utc_now()
        provenance["exit_code"] = exit_code
    identity_error = None
    if nnue_records:
        try:
            preflight.recheck_match(nnue_records, cc_args)
            if provenance is not None:
                provenance["nnue_inputs_unchanged_after_run"] = True
        except preflight.PreflightError as error:
            identity_error = error
            if provenance is not None:
                provenance["nnue_inputs_unchanged_after_run"] = False
                provenance["nnue_identity_error"] = str(error)
    if provenance is not None:
        write_json(Path(args.provenance_path), provenance)
    if identity_error is not None:
        raise LauncherError(f"NNUE identity changed during the run. Evidence retained at {log_out}") from identity_error
    # A non-zero exit is a failure on its own, whatever the artifacts say, except after a stop we delivered: then
    # the exit status of an interrupted cutechess-cli means nothing and the log and PGN decide.
    if exit_code != 0 and not stop:
        raise LauncherError(f"Cute Chess exited with code {exit_code}. Evidence retained at {log_out}")
    # Exit 0 does not mean the SPRT finished: with -recover Cute Chess ends the match after its engines are
    # killed and still exits 0 (#296). Completion is decided from the log and PGN.
    verdict = load_match_validation().classify_files(log_out, pgn_out, expected_games=max_games, sprt=True,
                                                    max_unterminated=args.concurrency, stop_requested=bool(stop))
    if provenance is not None:
        provenance["completion"] = {"state": verdict.state, "games": verdict.games, "abandoned": verdict.abandoned,
                                    "unterminated": verdict.unterminated, "complete_pairs": verdict.complete_pairs,
                                    "reasons": verdict.reasons, "notes": verdict.notes}
    stopped_valid = bool(stop) and record_stop(stop, verdict, provenance)
    if verdict.success:  # after the verdict, never part of it
        if provenance is not None:
            write_json(Path(args.provenance_path), provenance)  # the verdict is on disk before anything optional runs
        run_postprocess(pgn_out, new_jar, provenance)
    if provenance is not None:
        write_json(Path(args.provenance_path), provenance)
    print(f"\nCompletion: {verdict.describe()}")
    if stopped_valid:
        return STOPPED_EXIT_CODE
    if not verdict.success:
        raise LauncherError(f"The run did not complete ({verdict.state}). Evidence retained at {log_out}")
    print(f"\nSPRT complete. Log: {log_out}")
    return 0


STOPPED_EXIT_CODE = 2   # a run stopped on request is neither complete (0) nor a failure (1)
STOP_GRACE_SECONDS = 120.0
LAUNCHER_STARTED = time.time()  # a stop file older than this launcher belongs to an earlier run


def kill_tree(process: subprocess.Popen) -> None:
    """Kills cutechess-cli and the engines it started. Killing the parent alone leaves the engine JVMs running."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True, timeout=30)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)  # cutechess-cli leads its own session, so its pid is the group id
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()


def attach_job(process: subprocess.Popen):
    """Windows only: puts cutechess-cli in a Job Object, so its engines stay reachable after it dies (taskkill /T walks
    parent links, and a dead parent has none). Returns the job handle, or None when there is none. The engines start
    after cutechess-cli has parsed its arguments, which is long after this call."""
    if os.name != "nt":
        return None
    import ctypes
    kernel = ctypes.windll.kernel32  # type: ignore[attr-defined]
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    kernel.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    return job_for(int(process._handle), kernel)  # type: ignore[attr-defined]


def job_for(process_handle: int, kernel) -> Any:
    """Creates a Job Object and assigns the process to it. Fails closed: without the job the engines could be left running if
    cutechess-cli dies, so a failure raises LauncherError (the caller stops the process), and a job that was created is
    closed first. `kernel` is the Windows kernel32 API, passed in so the failure paths can be tested anywhere."""
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise LauncherError(f"Could not create a Windows Job Object (error {kernel.GetLastError()}), so cutechess-cli was "
                            "stopped: its engines could be left running if it died. Run the launcher from a normal console "
                            "session and not inside a job that forbids creating one.")
    if not kernel.AssignProcessToJobObject(job, process_handle):
        error = kernel.GetLastError()
        kernel.CloseHandle(job)
        raise LauncherError(f"Could not put cutechess-cli in a Windows Job Object (error {error}), so it was stopped: its "
                            "engines could be left running if it died. A job that forbids nesting, or a policy on this "
                            "host, can cause this.")
    return job


def sweep_descendants(process: subprocess.Popen, job=None) -> None:
    """Kills whatever cutechess-cli started and left behind, after cutechess-cli itself has gone or been killed. It reaches
    only that process group (POSIX) or job (Windows), never an unrelated process."""
    if os.name == "nt":
        if job:
            import ctypes
            kernel = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            kernel.TerminateJobObject(job, 1)
            kernel.CloseHandle(ctypes.c_void_p(job))
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)  # the group outlives its leader while any member is alive
    except (ProcessLookupError, PermissionError):
        pass


def stream_cutechess(cutechess: str, cc_args: Sequence[str], log_out: str, stop: Optional[Dict[str, Any]] = None,
                     stop_grace_seconds: float = STOP_GRACE_SECONDS, stale_before: Optional[float] = None) -> int:
    """Runs cutechess-cli, echoing every line to the console and the log, flushed as it arrives.

    A stop request is the file `<log_out>.stop` (see tools/match_stop.py) or SIGINT/SIGTERM sent to this launcher.
    It is delivered to cutechess-cli once, and cutechess-cli runs in its own console (Windows) or session (POSIX), so
    nothing aimed at it can reach this process: the launcher keeps reading until cutechess-cli is gone and then
    returns, so the caller can validate and record the run. If cutechess-cli is still running `stop_grace_seconds`
    after the interrupt it is killed together with its engines. A stop requested while the launcher was still in its
    preflight (the stop file is newer than the launcher, or than `stale_before`) means the match is not launched at
    all. A signal that arrives after a stop was requested is ignored until the launcher exits, so the archive is
    always finalized. `stop`, when given, is filled in only if a stop was requested."""
    info: Dict[str, Any] = stop if stop is not None else {}
    stop_file = Path(log_out + ".stop")
    if stop_file.exists():
        fresh = stop_file.stat().st_mtime >= (LAUNCHER_STARTED if stale_before is None else stale_before)
        stop_file.unlink(missing_ok=True)  # a leftover from an earlier run must not end this one at once
        if fresh:
            raise LauncherError("A stop was requested before the match started, so nothing was launched.")
    requested, done, sources = threading.Event(), threading.Event(), []

    def on_signal(signum, _frame):
        sources.append(signal.Signals(signum).name)
        requested.set()

    previous = {}
    for name in ("SIGINT", "SIGTERM"):
        try:
            previous[getattr(signal, name)] = signal.signal(getattr(signal, name), on_signal)
        except ValueError:  # not the main thread: only the stop file works then
            break
    process = None
    job = None
    try:
        with open(log_out, "w", encoding="utf-8", buffering=1) as log:
            # Its own hidden console on Windows, its own session elsewhere: the one place an interrupt for it cannot land on us.
            process = subprocess.Popen([cutechess, *cc_args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                       start_new_session=os.name != "nt",
                                       # a launcher started in the background inherits an ignored SIGINT, and the stop would do nothing
                                       preexec_fn=None if os.name == "nt" else lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
            assert process.stdout is not None
            job = attach_job(process)

            def watch():
                while not (done.is_set() or requested.is_set()):
                    if stop_file.exists():
                        sources.append("stop file")
                        requested.set()
                    done.wait(0.5)
                if done.is_set() or process.poll() is not None:
                    return
                info.update(requested_utc=utc_now(), source=sources[0])
                delivered = True
                if os.name == "nt":
                    delivered = subprocess.run([sys.executable, str(SCRIPT_DIR / "match_stop.py"), "--deliver", str(process.pid)],
                                               check=False, timeout=30).returncode == 0
                else:
                    process.send_signal(signal.SIGINT)
                info["delivered_utc"] = utc_now()
                if not delivered and process.poll() is None:  # no interrupt reached it: waiting out the grace period would change nothing
                    info["delivery_failed"] = True
                    kill_tree(process)
                    return
                try:
                    process.wait(timeout=stop_grace_seconds)
                except subprocess.TimeoutExpired:
                    info["killed_after_seconds"] = stop_grace_seconds
                    kill_tree(process)

            watcher = threading.Thread(target=watch, daemon=True)
            watcher.start()
            for line in process.stdout:
                line = line.rstrip("\n")
                print(line, flush=True)
                log.write(line + "\n")
                log.flush()
            exit_code = process.wait()
            done.set()
            watcher.join()
            if info:
                info["cutechess_exit_code"] = exit_code
            return exit_code
    finally:
        done.set()
        if process is not None and process.poll() is None:  # an exception while reading must not leave the engines running
            kill_tree(process)
        if process is not None:  # cutechess-cli may have died on its own and left engines behind
            sweep_descendants(process, job)
        stop_file.unlink(missing_ok=True)
        for number, handler in previous.items():
            # After a stop the launcher still has to validate and write the record: a second Ctrl+C must not end it.
            signal.signal(number, signal.SIG_IGN if info else handler)


def record_stop(stop: Dict[str, Any], verdict, provenance: Optional[Dict[str, Any]]) -> bool:
    """Writes a requested stop into the provenance record, prints what it left behind, and says whether the archive is
    a valid interrupted run (INTERRUPTED, not INVALID_EVIDENCE). Both launchers use this after validating with
    `stop_requested=True`."""
    if verdict.success:  # the run reached its boundary or cap before the stop took effect: that result stands, with no stop block
        print(f"\nA stop was requested ({stop.get('source')}) but the run had already completed ({verdict.state}); "
              f"the stop changed nothing.")
        return False
    # Cute Chess closes its log after a delivered interrupt. A log without the closing statistics (it was killed, or
    # the log was cut) cannot be told apart from a truncated one, so it is not a valid interrupted archive.
    valid = verdict.state == "INTERRUPTED" and verdict.closed
    if provenance is not None:
        provenance["stop"] = {**stop, "finished_games_in_log": verdict.games,
                              "finished_games_unrecorded_in_pgn": verdict.unrecorded,
                              "games_in_flight_discarded": verdict.in_flight, "archive_valid": valid}
    print(f"\nStopped on request ({stop.get('source')}, cutechess-cli exit code {stop.get('cutechess_exit_code')}"
          f"{', killed after the grace period' if 'killed_after_seconds' in stop else ''}"
          f"{', no interrupt could be delivered' if stop.get('delivery_failed') else ''}).")
    print("The archive is a valid interrupted run." if valid else
          f"The archive is NOT a valid interrupted run ({verdict.state}"
          f"{'' if verdict.closed else ', the log has no closing statistics'}); the evidence is retained as it is.")
    return valid


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        return run(argv)
    except LauncherError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
