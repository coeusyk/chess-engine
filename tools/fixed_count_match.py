#!/usr/bin/env python3
"""A fixed-count cutechess-cli match between two engine JARs, with no SPRT stopping rule (#319, for #260).

Why it exists: sprt.ps1 and sprt_linux.py always pass `-sprt`, and `-sprt` with any alpha and beta still stops a match
when a bound is crossed, so the game count would depend on the results. The #260 characterization is a fixed
count of 4,000 games (2,000 opening pairs) analysed offline as a pooled pair estimate, with a recorded opening seed.

It is Python so it runs unchanged on native Windows (where deciding runs belong, CLAUDE.md section 6) and on Linux. It
reuses sprt_linux.py for the argument construction, the provenance record, the hashing and the process streaming, so
the arguments are exactly what sprt.ps1 builds minus the `-sprt` group, plus `-srand`. The historical sprt.ps1, its
hash and every frozen run folder are not touched.

Differences from the SPRT launchers, on purpose:
- `--games` and `--seed` are required. The seed is part of the argument array and of the provenance.
- `--prepare-only` writes the argument manifest and a provenance record (file names and SHA-256 hashes of the two
  engine JARs, the opening book, this launcher and the Cute Chess executable, plus the argument array hash, the game
  count and the seed) and launches nothing.
- `--expected-provenance-path` refuses to launch unless the arguments AND those hashes equal the prepared record,
  so a swapped JAR, book, launcher or Cute Chess build is caught, not only a changed argument.
- After the run, a non-zero Cute Chess exit fails on its own. Otherwise completion is decided from the log and PGN by
  tools/match_validation.py, and only COMPLETE_CAP counts as success (`Fixed-count run complete`).

It launches no games unless it is run without `--prepare-only`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
SCHEMA = "fixed-count-provenance/1"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
    if spec is None or spec.loader is None:
        raise SystemExit(f"tools/{name}.py is missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sprt_linux = _load("sprt_linux")
nnue_preflight = _load("nnue_preflight")
LauncherError = sprt_linux.LauncherError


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


def build_arguments(java: str, new_jar: str, old_jar: str, tc: str, games: int, concurrency: int, engine_threads: int,
                    new_options: Sequence[str], old_options: Sequence[str], pgn_out: str, openings_file: Optional[str],
                    opening_order: str, seed: int, new_param_overrides: Optional[str] = None,
                    old_param_overrides: Optional[str] = None, new_jvm_args: Sequence[str] = (),
                    old_jvm_args: Sequence[str] = ()) -> List[str]:
    """The sprt.ps1 argument array with the `-sprt` group removed, `-games` set to the fixed count and `-srand` last.
    The opt-in parameter override files (#410) become `arg=--param-overrides arg=FILE` right after the jar of their side,
    which is the engine's startup route for evaluation parameters. The opt-in JVM arguments (#412) are passed to
    sprt_linux.build_arguments unchanged. Without either the array is unchanged."""
    args = sprt_linux.build_arguments(java, new_jar, old_jar, tc, games, 0.0, 0.0, 0.05, 0.05, concurrency, engine_threads,
                                      new_options, old_options, pgn_out, openings_file, opening_order, seed,
                                      new_jvm_args, old_jvm_args)
    start = args.index("-sprt")
    del args[start:start + 5]  # "-sprt" and its elo0, elo1, alpha, beta
    for segment, jar, overrides in reversed(list(zip(engine_segments(args), (new_jar, old_jar), (new_param_overrides, old_param_overrides)))):
        if overrides:
            at = next(i for i in segment if args[i] == f"arg={jar}") + 1
            # absolute: Cute Chess starts the engine in its own working directory, where a relative path is not found
            args[at:at] = ["arg=--param-overrides", f"arg={os.path.abspath(overrides)}"]
    return args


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
    says so in a WARNING line) is refused as well. Searches nothing: the engine gets `uci` and `quit` only."""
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
        echo = next((m for m in map(PARAM_ECHO.match, (l.strip() for l in stderr)) if m), None)
        if echo is None:
            raise LauncherError(f"The engine of side {side} did not echo its parameters: this jar does not apply --param-overrides.")
        applied = {k.strip(): int(v) for k, _, v in (item.partition("=") for item in echo.group(1).split(",") if item.strip())}
        if applied != expected:
            raise LauncherError(f"The engine of side {side} applied {applied}, the file asks for {expected}.")
        records["new" if side == 0 else "old"] = {"applied": applied, "file_sha256": sprt_linux.file_sha256(Path(path))}
    return records


def build_record(*, args: argparse.Namespace, cutechess: str, java: str, new_jar: str, old_jar: str, book: Optional[str],
                 cc_args: Sequence[str], wsl: bool) -> Dict[str, Any]:
    parameters = {"tc": args.tc, "games": args.games, "seed": args.seed, "concurrency": args.concurrency,
                  "engine_threads": args.engine_threads, "opening_order": args.opening_order,
                  **({"new_jvm_args": args.new_jvm_arg} if args.new_jvm_arg else {}),
                  **({"old_jvm_args": args.old_jvm_arg} if args.old_jvm_arg else {}),
                  "new_options": [sprt_linux.redact_option(o) for o in args.new_option],
                  "old_options": [sprt_linux.redact_option(o) for o in args.old_option]}
    record = sprt_linux.build_provenance(
        launcher_path=Path(__file__).resolve(), new_jar=Path(new_jar), old_jar=Path(old_jar),
        opening_book=None if book is None else Path(book), parameters=parameters, arguments=cc_args,
        java_line=sprt_linux.first_line_of([java, "-version"]),
        cutechess_line=sprt_linux.first_line_of([cutechess, "--version"]), host=sprt_linux.collect_host(), wsl=wsl,
        launcher_git_commit=sprt_linux.first_line_of(["git", "-C", str(SCRIPT_DIR), "rev-parse", "HEAD"]),
        started_utc=sprt_linux.utc_now())
    native_windows = platform.system() == "Windows" and not wsl
    record["schema"] = SCHEMA
    record["authoritative"] = native_windows
    record["authoritative_reason"] = ("Native Windows, the platform CLAUDE.md section 6 requires for deciding runs." if native_windows
                                      else sprt_linux.AUTHORITATIVE_REASON)
    record["cutechess"] = {"file": Path(cutechess).name, "sha256": sprt_linux.file_sha256(Path(cutechess))}
    return record


def verify_nnue_sides(args: argparse.Namespace, cc_args: Sequence[str]) -> Dict[str, Any]:
    try:
        return nnue_preflight.verify_match(cc_args, nnue_preflight.match_pins(args))
    except nnue_preflight.PreflightError as error:
        raise LauncherError(str(error)) from error


def recheck_nnue_sides(records: Mapping[str, Any], cc_args: Sequence[str]) -> None:
    try:
        nnue_preflight.recheck_match(records, cc_args)
    except nnue_preflight.PreflightError as error:
        raise LauncherError(str(error)) from error


def refuse_aliases(outputs: Mapping[str, Optional[str]], inputs: Mapping[str, Optional[str]]) -> None:
    try:
        nnue_preflight.refuse_aliases(outputs, inputs)
    except nnue_preflight.PreflightError as error:
        raise LauncherError(str(error)) from error


def check_expected(expected: Mapping[str, Any], actual: Mapping[str, Any]) -> None:
    """Refuse to launch unless every relevant hash and the argument array equal the prepared record."""
    def get(record, *path):
        for key in path:
            record = record.get(key) if isinstance(record, Mapping) else None
        return record

    checks = [("argument array", ("argument_array_sha256",)), ("candidate JAR", ("engines", "new", "sha256")),
              ("baseline JAR", ("engines", "old", "sha256")), ("opening book", ("opening_book", "sha256")),
              ("launcher", ("launcher", "sha256")), ("Cute Chess executable", ("cutechess", "sha256")),
              ("game count", ("parameters", "games")), ("seed", ("parameters", "seed")),
              ("time control", ("parameters", "tc")), ("concurrency", ("parameters", "concurrency")),
              ("candidate parameter file", ("param_overrides", "new", "sha256")),
              ("baseline parameter file", ("param_overrides", "old", "sha256")),
              ("candidate network SHA-256", ("nnue_preflight", "new", "nnue_sha256")),
              ("candidate network uuid", ("nnue_preflight", "new", "pinned_uuid")),
              ("baseline network SHA-256", ("nnue_preflight", "old", "nnue_sha256")),
              ("baseline network uuid", ("nnue_preflight", "old", "pinned_uuid"))]
    differences = [label for label, path in checks if get(expected, *path) != get(actual, *path)]
    if get(expected, "schema") != SCHEMA:
        differences.insert(0, "record schema")
    if differences:
        raise LauncherError("The run differs from the prepared record: " + ", ".join(differences) + ".")


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run a fixed-count cutechess-cli match (no SPRT) between two engine JARs.")
    p.add_argument("--new", required=True, help="Candidate engine JAR.")
    p.add_argument("--old", required=True, help="Baseline engine JAR.")
    p.add_argument("--games", type=int, required=True, help="Total games, an even number (pairs of openings).")
    p.add_argument("--seed", type=int, required=True, help="Opening seed for -srand, recorded in the provenance.")
    p.add_argument("--tc", default="5+0.05")
    p.add_argument("--concurrency", type=int, default=6)
    p.add_argument("--engine-threads", type=int, default=1)
    p.add_argument("--openings-file", default=None)
    p.add_argument("--allow-startpos", action="store_true")
    p.add_argument("--opening-order", choices=("random", "sequential"), default="random")
    p.add_argument("--new-option", action="append", default=[], metavar="NAME=VALUE")
    p.add_argument("--old-option", action="append", default=[], metavar="NAME=VALUE")
    p.add_argument("--new-param-overrides", default="", metavar="FILE",
                   help="Opt-in: a KEY=VALUE evaluation parameter file for the candidate only (--param-overrides of the engine). "
                        "The launch is refused unless the engine echoes exactly these parameters.")
    p.add_argument("--old-param-overrides", default="", metavar="FILE", help="Opt-in: the same for the baseline.")
    p.add_argument("--no-postprocess", action="store_true",
                   help="Opt-in: skip the light PGN pass after a complete run (a tuning loop plays many short matches).")
    p.add_argument("--new-jvm-arg", action="append", default=[], metavar="-DNAME=VALUE",
                   help="Opt-in: a -D system property for the candidate JVM only, e.g. -Dvex.off=lmr (#412).")
    p.add_argument("--old-jvm-arg", action="append", default=[], metavar="-DNAME=VALUE",
                   help="Opt-in: a -D system property for the baseline JVM only.")
    p.add_argument("--new-nnue-uuid", default="", help="Pinned uuid of the candidate network (required with EvalType=NNUE).")
    p.add_argument("--new-nnue-sha256", default="", help="Pinned SHA-256 of the candidate network file.")
    p.add_argument("--old-nnue-uuid", default="", help="Pinned uuid of the baseline network (EvalType=NNUE baseline only).")
    p.add_argument("--old-nnue-sha256", default="", help="Pinned SHA-256 of the baseline network file.")
    p.add_argument("--log-path", required=True)
    p.add_argument("--pgn-path", required=True)
    p.add_argument("--prepare-only", action="store_true")
    p.add_argument("--argument-manifest-path", default="")
    p.add_argument("--provenance-path", required=True)
    p.add_argument("--expected-argument-manifest-path", default="")
    p.add_argument("--expected-provenance-path", default="")
    return p.parse_args(argv)


def run(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> int:
    args = parse_args(argv)
    env = dict(os.environ if env is None else env)
    if args.games <= 0 or args.games % 2:
        raise LauncherError("--games must be a positive even number: each opening is played twice (-repeat).")
    if args.seed < 0:
        raise LauncherError("--seed must be a non-negative integer.")
    if args.prepare_only and not args.argument_manifest_path:
        raise LauncherError("--prepare-only requires --argument-manifest-path.")

    cutechess = sprt_linux.locate_cutechess(env)
    java = sprt_linux.java_command(env)
    for label, jar in (("New", args.new), ("Old", args.old)):
        if not Path(jar).is_file():
            raise LauncherError(f"{label} engine JAR not found: {jar}")
    new_jar, old_jar = os.path.abspath(args.new), os.path.abspath(args.old)
    book = sprt_linux.resolve_book(args.openings_file, args.allow_startpos)
    pgn_out, log_out = os.path.abspath(args.pgn_path), os.path.abspath(args.log_path)
    if pgn_out == log_out:
        raise LauncherError("--log-path and --pgn-path must be different files.")
    refuse_aliases(
        outputs={"--log-path": log_out, "--pgn-path": pgn_out, "--provenance-path": args.provenance_path,
                 "--argument-manifest-path": args.argument_manifest_path},
        inputs={"candidate JAR": new_jar, "baseline JAR": old_jar, "opening book": book, "Cute Chess executable": cutechess,
                "launcher": __file__, "sprt_linux.py": sprt_linux.__file__,
                "match_validation.py": str(SCRIPT_DIR / "match_validation.py"),
                "--new-param-overrides": args.new_param_overrides, "--old-param-overrides": args.old_param_overrides,
                "--expected-argument-manifest-path": args.expected_argument_manifest_path,
                "--expected-provenance-path": args.expected_provenance_path})
    for output in (pgn_out, log_out):
        Path(output).parent.mkdir(parents=True, exist_ok=True)

    override_files = {side: path for side, path in ((0, args.new_param_overrides), (1, args.old_param_overrides)) if path}
    for side, path in override_files.items():
        if not Path(path).is_file():
            raise LauncherError(f"Parameter override file not found: {path}")
    cc_args = build_arguments(java, new_jar, old_jar, args.tc, args.games, args.concurrency, args.engine_threads,
                              args.new_option, args.old_option, pgn_out, book, args.opening_order, args.seed,
                              new_param_overrides=args.new_param_overrides or None,
                              old_param_overrides=args.old_param_overrides or None,
                              new_jvm_args=args.new_jvm_arg, old_jvm_args=args.old_jvm_arg)
    manifest = {"Executable": os.path.abspath(cutechess), "Arguments": cc_args}
    if args.expected_argument_manifest_path:
        expected = json.loads(Path(args.expected_argument_manifest_path).read_text(encoding="utf-8-sig"))
        if expected.get("Executable") != manifest["Executable"] or list(expected.get("Arguments", [])) != cc_args:
            raise LauncherError("Actual Cute Chess arguments differ from the prepared manifest.")
    nnue_records = verify_nnue_sides(args, cc_args)
    record = build_record(args=args, cutechess=cutechess, java=java, new_jar=new_jar, old_jar=old_jar, book=book,
                          cc_args=cc_args, wsl=sprt_linux.is_wsl(env=env))
    if nnue_records:
        record["nnue_preflight"] = nnue_records
    if override_files:  # names and hashes only, never the path of the file
        record["param_overrides"] = {("new" if side == 0 else "old"): {"file": Path(path).name,
                                                                          "sha256": sprt_linux.file_sha256(Path(path))}
                                     for side, path in override_files.items()}
    if args.expected_provenance_path:
        check_expected(json.loads(Path(args.expected_provenance_path).read_text(encoding="utf-8-sig")), record)
    if args.argument_manifest_path:
        sprt_linux.write_json(Path(args.argument_manifest_path), manifest)
    sprt_linux.write_json(Path(args.provenance_path), record)

    print(f"Fixed count: new vs old  games={args.games}  seed={args.seed}  TC={args.tc}  concurrency={args.concurrency}"
          f"  threads/engine={args.engine_threads}")
    print(f"NEW : {new_jar}\nOLD : {old_jar}\nPGN : {pgn_out}\nLOG : {log_out}")
    print(f"Opening book: {book if book else '(none)'}\n")
    if args.prepare_only:
        return 0

    recheck_nnue_sides({side: r for side, r in nnue_records.items() if r.get("nnue_sha256")}, cc_args)
    if override_files:
        record["param_overrides_echo"] = verify_param_overrides(cc_args, override_files)
        sprt_linux.write_json(Path(args.provenance_path), record)
    stop: Dict[str, Any] = {}
    exit_code = sprt_linux.stream_cutechess(cutechess, cc_args, log_out, stop)
    record["finished_utc"] = sprt_linux.utc_now()
    record["exit_code"] = exit_code
    if nnue_records:
        # Cute Chess starts each engine itself, and restarts it under -recover, after the last check. The
        # engine's strict mode catches a network that cannot be loaded but not a different valid one, so the
        # file is checked again once the run is over, and the result is part of the evidence.
        try:
            recheck_nnue_sides({side: r for side, r in nnue_records.items() if r.get("nnue_sha256")}, cc_args)
            record["nnue_network_unchanged_after_run"] = True
        except LauncherError:
            record["nnue_network_unchanged_after_run"] = False
            sprt_linux.write_json(Path(args.provenance_path), record)
            raise LauncherError("A network file changed during the run, so the results are not attributable to the "
                                "pinned network. Evidence retained at " + log_out)
    if override_files:
        # Cute Chess starts each engine itself, and restarts it under -recover, so the file is read again during the run.
        changed = [side for side, path in override_files.items()
                   if sprt_linux.file_sha256(Path(path)) != record["param_overrides"]["new" if side == 0 else "old"]["sha256"]]
        record["param_overrides_unchanged_after_run"] = not changed
        if changed:
            sprt_linux.write_json(Path(args.provenance_path), record)
            raise LauncherError("A parameter override file changed during the run, so the results are not attributable to "
                                "the checked parameters. Evidence retained at " + log_out)
    sprt_linux.write_json(Path(args.provenance_path), record)
    # A non-zero exit is a failure on its own, whatever the artifacts say, except after a stop we delivered (the
    # exit status of an interrupted cutechess-cli means nothing then, and the log and PGN decide).
    if exit_code != 0 and not stop:
        raise LauncherError(f"Cute Chess exited with code {exit_code}. Evidence retained at {log_out}")
    verdict = sprt_linux.load_match_validation().classify_files(log_out, pgn_out, expected_games=args.games, sprt=False,
                                                               max_unterminated=args.concurrency, stop_requested=bool(stop))
    record["completion"] = {"state": verdict.state, "games": verdict.games, "abandoned": verdict.abandoned,
                            "unterminated": verdict.unterminated, "complete_pairs": verdict.complete_pairs,
                            "reasons": verdict.reasons, "notes": verdict.notes}
    stopped_valid = bool(stop) and sprt_linux.record_stop(stop, verdict, record)
    if verdict.state == "COMPLETE_CAP" and not args.no_postprocess:  # after the verdict, never part of it
        sprt_linux.write_json(Path(args.provenance_path), record)  # the verdict is on disk before anything optional runs
        sprt_linux.run_postprocess(pgn_out, new_jar, record)
    sprt_linux.write_json(Path(args.provenance_path), record)
    print(f"\nCompletion: {verdict.describe()}")
    if stopped_valid:
        return sprt_linux.STOPPED_EXIT_CODE
    if verdict.state != "COMPLETE_CAP":
        raise LauncherError(f"The run did not complete ({verdict.state}). Evidence retained at {log_out}")
    print(f"\nFixed-count run complete. Log: {log_out}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        return run(argv)
    except LauncherError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
