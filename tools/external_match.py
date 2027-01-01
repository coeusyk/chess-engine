#!/usr/bin/env python3
"""A fixed-count cutechess-cli match of the pinned Vex jar against one external engine (Phase 23).

The engines are described in tools/external-engines.json and live outside the repository, in the folder named by
VEX_EXTERNAL_ENGINES. Every artifact is checked against its pinned SHA-256 before anything launches, and so is the Vex
jar (the Phase 23 baseline is the published v0.8.1 jar).

It reuses sprt_linux.py for the opening resolution, the Cute Chess lookup, hashing, the provenance record, the process
streaming, stop handling and the completion validation, so a run leaves the same kind of archive as
tools/fixed_count_match.py. What is new is only the engine side: the match defaults in the config (one thread each, 64 MB
hash where the engine has the option, no books, no adjudication, paired openings), and a guard that refuses any option the
engine did not advertise or that would weaken it (UCI_LimitStrength, UCI_Elo, Skill Level, nodestime).

`--prepare-only` writes the argument manifest and the provenance record and launches nothing. Games are played only when
it is run without it. Run it on native Windows with the same host gates as every other match (CLAUDE.md section 6).

Host gates: a real run refuses to start while any Cute Chess process (a match or the GUI) is running and when free memory
is below the config's floor. The mean CPU gate (at most 15 percent) is not measured here, so it stays a check the operator
makes before launching, as it is for the other launchers.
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
CONFIG = SCRIPT_DIR / "external-engines.json"
SCHEMA = "external-match-provenance/1"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
    if spec is None or spec.loader is None:
        raise SystemExit(f"tools/{name}.py is missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sprt_linux = _load("sprt_linux")
evaluator_check = _load("evaluator_check")
LauncherError = sprt_linux.LauncherError


def load_config(path: Path = CONFIG) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def find_engine(config: Mapping[str, Any], engine_id: str) -> Dict[str, Any]:
    for engine in config["engines"]:
        if engine["id"] == engine_id:
            return engine
    raise LauncherError(f"Unknown engine '{engine_id}'. Known: " + ", ".join(e["id"] for e in config["engines"]))


def select_vex(config: Mapping[str, Any], profile: Optional[str]) -> Dict[str, Any]:
    """The Vex side: the published baseline, or a named profile from the config's vex_profiles."""
    if profile is None:
        return config["vex"]
    profiles = config.get("vex_profiles", {})
    if profile not in profiles:
        raise LauncherError(f"Unknown Vex profile '{profile}'. Known: " + ", ".join(sorted(profiles)))
    return profiles[profile]


def with_vex(config: Mapping[str, Any], profile: Optional[str]) -> Dict[str, Any]:
    """A copy of the config whose Vex side is the profile, so every pin and option check applies to it unchanged."""
    return {**config, "vex": select_vex(config, profile)}


def refuse_unverifiable(cc_args: Sequence[str], vex: Mapping[str, Any], replay=evaluator_check.replay_options,
                        probe=evaluator_check.probe) -> None:
    """The evaluator check replays first moves from this very argument list. Refuse before any game if a replay would
    send other options or start differently than the match does, if the list gives it nothing to hold the replay to, if
    an arm the check needs does not start, or if an NNUE side does not load the network the Vex entry pins
    (network_sha256). The network arm of a Classical side may fail to start: a jar without a bundled network is checked
    on its own evaluator alone."""
    errors = evaluator_check.preflight({"Arguments": list(cc_args)}, None, replay, probe, network_sha256=vex.get("network_sha256"))
    if errors:
        raise LauncherError("The evaluator check could not stand for this match: " + "; ".join(errors))


def refuse_jvm_environment(env: Mapping[str, str]) -> None:
    """JVM option variables change every Java engine of the match in ways no argument list records, and the replay would
    not see them."""
    set_here = [name for name in evaluator_check.JVM_ENV if name in {k.upper() for k in env}]
    if set_here:
        raise LauncherError("Unset " + ", ".join(set_here) + " before a match: JVM option variables change the engines in a way the "
                            "argument manifest does not record, and the evaluator check removes them from its replays.")


def fill(text: str, root: str, java: str) -> str:
    out = text.replace("{java}", java)
    return os.path.normpath(out.replace("{root}", root)) if "{root}" in text else out


def option_tokens(options: Mapping[str, Any]) -> List[str]:
    return [f"option.{name}={str(value).lower() if isinstance(value, bool) else value}" for name, value in options.items()]


def _norm(name: str) -> str:
    return " ".join(name.split()).casefold()


def check_identity(engine: Mapping[str, Any]) -> None:
    """The id is the match name, so it has to survive the validator's \\S+ parsing and cannot be the Vex side's name."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", engine["id"]) or engine["id"].casefold() == "vex":
        raise LauncherError(f"Engine id '{engine['id']}' must be one word of letters, digits, '.', '_' or '-', and not 'Vex'.")


def check_options(config: Mapping[str, Any], engine: Mapping[str, Any]) -> None:
    """Never send an option the engine did not advertise or one that would limit its strength, on either side of the match.
    Names are compared ignoring case and spacing, and Hash and Threads must equal the config's match values."""
    check_identity(engine)
    banned = {_norm(n) for n in config["never_send_options"]}
    match = config["match"]
    fixed = {"threads": match["threads_per_engine"], "hash": match["hash_mb"]}
    for label, options in ((engine["id"], engine["options"]), ("Vex", config["vex"]["options"])):
        seen = set()
        for name, value in options.items():
            key = _norm(name)
            if key in seen:
                raise LauncherError(f"{label}: option {name} is listed twice (names are compared ignoring case and spacing).")
            seen.add(key)
            if key in banned:
                raise LauncherError(f"{label}: option {name} would limit strength and is never sent.")
            if key in fixed and value != fixed[key]:
                raise LauncherError(f"{label}: option {name} is {value}, the match config requires {fixed[key]}.")
    for name in engine["options"]:
        if name not in engine["uci_options"]:
            raise LauncherError(f"{engine['id']}: option {name} is not advertised by the engine.")


def check_launch_starts_artifact(engine: Mapping[str, Any], root: str, java: str) -> None:
    """The pin is on the artifact, so the launch command has to start exactly that file (relative arguments resolve
    against the engine's working directory, the way Cute Chess resolves them)."""
    launch = engine["launch"]
    base = fill(launch["dir"], root, java)
    tokens = [fill(launch["cmd"], root, java)] + [fill(a, root, java) for a in launch["args"]]
    started = {os.path.normcase(os.path.abspath(t if os.path.isabs(t) else os.path.join(base, t))) for t in tokens}
    if os.path.normcase(os.path.abspath(os.path.join(root, engine["artifact"]))) not in started:
        raise LauncherError(f"{engine['id']}: the launch command does not start the pinned artifact {engine['artifact']}.")


def refuse_aliases(outputs: Sequence[str], inputs: Sequence[str]) -> None:
    """No output file may be, or replace, a verified input or another output."""
    out = [os.path.normcase(os.path.abspath(p)) for p in outputs]
    if len(set(out)) != len(out):
        raise LauncherError("The log, PGN, provenance and manifest paths must all be different files.")
    clash = set(out) & {os.path.normcase(os.path.abspath(p)) for p in inputs}
    if clash:
        raise LauncherError("An output path is also an input that was verified (" + ", ".join(sorted(os.path.basename(c) for c in clash)) + ").")


def free_memory_mib() -> int:
    if os.name == "nt":
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in (
                "total_phys", "avail_phys", "total_page", "avail_page", "total_virtual", "avail_virtual", "avail_extended")]
        status = Status()
        status.length = ctypes.sizeof(Status)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))  # type: ignore[attr-defined]
        return int(status.avail_phys // (1024 * 1024))
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    raise LauncherError("Cannot read free memory from /proc/meminfo.")


def cutechess_running() -> bool:
    """True if a Cute Chess process (cutechess-cli or the GUI) is running, a match or someone's manual games."""
    if os.name == "nt":
        listing = subprocess.run(["tasklist", "/FI", "IMAGENAME eq cutechess*", "/NH"], capture_output=True, text=True, check=False).stdout
        return "cutechess" in listing.lower()
    return any(subprocess.run(["pgrep", "-x", name], capture_output=True, check=False).returncode == 0
               for name in ("cutechess-cli", "cutechess"))


def refuse_if_busy(min_free_mib: int, free=free_memory_mib, running=cutechess_running) -> None:
    if running():
        raise LauncherError("Cute Chess is already running (a match or the GUI). One match at a time: close it first.")
    mib = free()
    if mib < min_free_mib:
        raise LauncherError(f"Free memory is {mib} MiB, below the {min_free_mib} MiB gate.")


def pgn_players(pgn_path: str) -> set:
    path = Path(pgn_path)
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return set(re.findall(r'^\[(?:White|Black) "([^"]*)"\]', text, re.M))


def build_arguments(config: Mapping[str, Any], engine: Mapping[str, Any], *, root: str, java: str, vex_jar: str, games: int,
                    seed: int, tc: str, concurrency: int, pgn_out: str, openings_file: Optional[str],
                    opening_order: str = "random") -> List[str]:
    check_options(config, engine)
    launch = engine["launch"]
    # The command, arguments and working directory are all explicit, so the evaluator check replays under exactly these.
    vex = ["-engine", "name=Vex", f"cmd={java}", "arg=--add-modules", "arg=jdk.incubator.vector", "arg=-jar", f"arg={vex_jar}",
           f"dir={os.path.dirname(vex_jar)}", "proto=uci"] + option_tokens(config["vex"]["options"])
    # The id, not the display name: tools/match_validation.py parses "Finished game N (A vs B)" with \S+ names.
    other = (["-engine", f"name={engine['id']}", f"cmd={fill(launch['cmd'], root, java)}"]
             + [f"arg={fill(a, root, java)}" for a in launch["args"]] + [f"dir={fill(launch['dir'], root, java)}", "proto=uci"]
             + option_tokens(engine["options"]))
    args = vex + other + ["-each", f"tc={tc}", "-games", str(games), "-repeat", "-recover", "-concurrency", str(concurrency),
                          "-ratinginterval", "10", "-pgnout", pgn_out]
    if openings_file:
        args += ["-openings", f"file={openings_file}", "format=epd", f"order={opening_order}", "plies=4"]
    return args + ["-srand", str(seed)]


def verify_pin(label: str, path: Path, expected: str) -> None:
    if not path.is_file():
        raise LauncherError(f"{label} not found: {path.name}")
    actual = sprt_linux.file_sha256(path)
    if actual != expected:
        raise LauncherError(f"{label} {path.name} has SHA-256 {actual}, the config pins {expected}.")


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fixed-count match of the pinned Vex jar against one external engine.")
    p.add_argument("--engine", required=True, help="Engine id from tools/external-engines.json.")
    p.add_argument("--vex", required=True, help="The Vex jar (the pinned v0.8.1 release asset, or the profile's jar).")
    p.add_argument("--vex-profile", default=None, help="A Vex side from vex_profiles in the config, default the baseline.")
    p.add_argument("--games", type=int, required=True, help="Total games, an even number (pairs of openings).")
    p.add_argument("--seed", type=int, required=True, help="Opening seed for -srand, recorded in the provenance.")
    p.add_argument("--tc", default=None, help="Time control, default from the config.")
    p.add_argument("--concurrency", type=int, default=None, help="Default from the config.")
    p.add_argument("--openings-file", default=None)
    p.add_argument("--opening-order", choices=("random", "sequential"), default="random",
                   help="sequential plays a frozen opening file from its first line on, so several matches get the same openings.")
    p.add_argument("--allow-startpos", action="store_true")
    p.add_argument("--log-path", required=True)
    p.add_argument("--pgn-path", required=True)
    p.add_argument("--provenance-path", required=True)
    p.add_argument("--argument-manifest-path", default="")
    p.add_argument("--prepare-only", action="store_true")
    return p.parse_args(argv)


def run(argv: Optional[Sequence[str]] = None, env: Optional[Mapping[str, str]] = None) -> int:
    args = parse_args(argv)
    env = dict(os.environ if env is None else env)
    refuse_jvm_environment(env)
    config = with_vex(load_config(), args.vex_profile)
    match = config["match"]
    tc = args.tc or match["tc"]
    concurrency = args.concurrency or match["concurrency"]
    if args.games <= 0 or args.games % 2:
        raise LauncherError("--games must be a positive even number: each opening is played twice (-repeat).")
    if args.seed < 0:
        raise LauncherError("--seed must be a non-negative integer.")
    if args.prepare_only and not args.argument_manifest_path:
        raise LauncherError("--prepare-only requires --argument-manifest-path.")
    root = env.get(config["root_env"])
    if not root or not Path(root).is_dir():
        raise LauncherError(f"Set {config['root_env']} to the external engines folder.")
    root = os.path.abspath(root)  # Cute Chess runs engines from their own folders, so a relative root would not mean the same file
    engine = find_engine(config, args.engine)
    verify_pin("Vex jar", Path(args.vex), config["vex"]["sha256"])
    artifact = Path(root) / engine["artifact"]
    verify_pin(engine["name"], artifact, engine["sha256"])

    cutechess = sprt_linux.locate_cutechess(env)
    java = sprt_linux.java_command(env)
    check_launch_starts_artifact(engine, root, java)
    book = sprt_linux.resolve_book(args.openings_file, args.allow_startpos)
    pgn_out, log_out = os.path.abspath(args.pgn_path), os.path.abspath(args.log_path)
    refuse_aliases([pgn_out, log_out, args.provenance_path] + ([args.argument_manifest_path] if args.argument_manifest_path else []),
                   [args.vex, str(artifact), str(CONFIG), cutechess] + ([book] if book else []))
    for output in (pgn_out, log_out):
        Path(output).parent.mkdir(parents=True, exist_ok=True)
    cc_args = build_arguments(config, engine, root=root, java=java, vex_jar=os.path.abspath(args.vex), games=args.games,
                              seed=args.seed, tc=tc, concurrency=concurrency, pgn_out=pgn_out, openings_file=book,
                              opening_order=args.opening_order)
    refuse_unverifiable(cc_args, config["vex"])

    parameters = {"tc": tc, "games": args.games, "seed": args.seed, "concurrency": concurrency,
                  "threads_per_engine": match["threads_per_engine"], "opening_order": args.opening_order, "adjudication": match["adjudication"]}
    record = sprt_linux.build_provenance(
        launcher_path=Path(__file__).resolve(), new_jar=Path(args.vex), old_jar=artifact,
        opening_book=None if book is None else Path(book), parameters=parameters, arguments=cc_args,
        java_line=sprt_linux.first_line_of([java, "-version"]), cutechess_line=sprt_linux.first_line_of([cutechess, "--version"]),
        host=sprt_linux.collect_host(), wsl=sprt_linux.is_wsl(env=env),
        launcher_git_commit=sprt_linux.first_line_of(["git", "-C", str(SCRIPT_DIR), "rev-parse", "HEAD"]),
        started_utc=sprt_linux.utc_now())
    native_windows = platform.system() == "Windows" and not record["platform"]["wsl"]
    record.update({"schema": SCHEMA, "authoritative": native_windows,
                   "authoritative_reason": "Native Windows." if native_windows else sprt_linux.AUTHORITATIVE_REASON,
                   "config_sha256": sprt_linux.file_sha256(CONFIG), "vex_profile": args.vex_profile,
                   "vex": {k: config["vex"].get(k) for k in ("name", "version", "artifact", "sha256", "source_commit", "source")},
                   "external_engine": {k: engine[k] for k in ("id", "name", "provenance", "source", "options", "ccrl")}})
    record["engines"]["new"]["name"], record["engines"]["old"]["name"] = "Vex", engine["name"]
    if args.argument_manifest_path:
        sprt_linux.write_json(Path(args.argument_manifest_path), {"Executable": os.path.abspath(cutechess), "Arguments": cc_args})
    sprt_linux.write_json(Path(args.provenance_path), record)

    print(f"External match: Vex vs {engine['name']}  games={args.games}  seed={args.seed}  TC={tc}  concurrency={concurrency}")
    print(f"PGN : {pgn_out}\nLOG : {log_out}\nOpening book: {book if book else '(none)'}\n")
    if args.prepare_only:
        return 0

    def pins_hold() -> Optional[str]:
        try:
            verify_pin("Vex jar", Path(args.vex), config["vex"]["sha256"])
            verify_pin(engine["name"], artifact, engine["sha256"])
        except LauncherError as error:
            return str(error)
        return None

    refuse_if_busy(match["min_free_memory_mib"])
    changed = pins_hold()  # the narrowest window the launcher can leave between the first check and the start
    if changed:
        raise LauncherError(f"An artifact changed after it was verified: {changed}")
    stop: Dict[str, Any] = {}
    exit_code = sprt_linux.stream_cutechess(cutechess, cc_args, log_out, stop)
    record["finished_utc"], record["exit_code"] = sprt_linux.utc_now(), exit_code
    changed = pins_hold()  # a changed file cannot be undone, so it is detected and the run is not accepted
    record["pin_recheck"] = {"ok": changed is None, "error": changed}
    if exit_code != 0 and not stop:
        sprt_linux.write_json(Path(args.provenance_path), record)
        raise LauncherError(f"Cute Chess exited with code {exit_code}. Evidence retained at {log_out}")
    verdict = sprt_linux.load_match_validation().classify_files(log_out, pgn_out, expected_games=args.games, sprt=False,
                                                               max_unterminated=concurrency, stop_requested=bool(stop))
    record["completion"] = {"state": verdict.state, "games": verdict.games, "abandoned": verdict.abandoned,
                            "unterminated": verdict.unterminated, "complete_pairs": verdict.complete_pairs,
                            "reasons": verdict.reasons, "notes": verdict.notes}
    stopped_valid = bool(stop) and sprt_linux.record_stop(stop, verdict, record)
    expected_players = {"Vex", engine["id"]}
    players = pgn_players(pgn_out)  # the validator checks that the evidence agrees with itself, not who played
    record["completion"]["players"] = sorted(players)
    wrong_players = bool(players - expected_players) or (verdict.success and players != expected_players)
    if verdict.state == "COMPLETE_CAP" and not changed and not wrong_players:  # only evidence that is valid in every respect
        sprt_linux.write_json(Path(args.provenance_path), record)  # the verdict is on disk before anything optional runs
        sprt_linux.run_postprocess(pgn_out, os.path.abspath(args.vex), record)
    sprt_linux.write_json(Path(args.provenance_path), record)
    print(f"\nCompletion: {verdict.describe()}")
    if changed:
        raise LauncherError(f"An artifact changed during the run, so it is not valid evidence: {changed}")
    if wrong_players:
        raise LauncherError(f"The PGN has players {sorted(players)}, expected {sorted(expected_players)}. Evidence retained at {log_out}")
    if stopped_valid:
        return sprt_linux.STOPPED_EXIT_CODE
    if verdict.state != "COMPLETE_CAP":
        raise LauncherError(f"The run did not complete ({verdict.state}). Evidence retained at {log_out}")
    print(f"\nExternal match complete. Log: {log_out}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        return run(argv)
    except LauncherError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
