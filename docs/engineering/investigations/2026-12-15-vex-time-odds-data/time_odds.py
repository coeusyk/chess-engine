#!/usr/bin/env python3
"""Vex 0.8.1 at 6+0.06 (NEW) against the same jar at 60+0.6 (OLD): fixed-count match, native Windows.

    time_odds.py prepare smoke|match   write the argument manifest and the prepared provenance, play nothing
    time_odds.py run     smoke|match   launch against the prepared manifest and provenance

fixed_count_match.py does all the work (manifest, provenance, engine handshake, stop file, process cleanup, validation).
It passes one clock to both engines, so this driver edits the argument array it builds, in three places:
  - `-each tc=...` is removed, because Cute Chess applies `-each` after the engine groups and it would replace both clocks;
  - each engine group gets its own `tc=`, and a `stderr=` file for the engine's TIMEDIAG lines;
  - the `-resign` and `-draw` groups are removed, so every game is played to a rules result.
JAVA and CUTECHESS come from the environment.
"""

import os
import pathlib
import sys

import fixed_count_match as fcm

RUN = pathlib.Path(__file__).resolve().parent.parent
CLOCKS = ("6+0.06", "60+0.6")  # NEW, OLD
STAGES = {"smoke": (2, 190453628), "match": (400, 386587536)}  # games, opening seed
OPTIONS = ("Hash=64", "EvalType=Classical", "OwnBook=false", "SyzygyOnline=false")  # both sides, Threads=1 is separate
JVM = "-Dvex.time.diagnostics=true"
HEAP = "-Xms256m -Xmx512m -XX:-UsePerfData"


def drop_group(args, flag):
    start = args.index(flag)
    end = start + 1
    while end < len(args) and not args[end].startswith("-"):
        end += 1
    del args[start:end]


def uneven(args, out):
    """The same argument array with one clock and one stderr file per engine, and no adjudication."""
    args = list(args)
    for flag in ("-each", "-resign", "-draw"):
        drop_group(args, flag)
    groups = fcm.sprt_linux.engine_segments(args)
    if len(groups) != 2 or any(a.startswith("tc=") for a in args):
        raise SystemExit("unexpected argument array")
    for group, clock, name in reversed(list(zip(groups, CLOCKS, ("new", "old")))):
        args[group.stop:group.stop] = [f"tc={clock}", f"stderr={out / (name + '.stderr.txt')}"]
    return args


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("prepare", "run") or sys.argv[2] not in STAGES:
        raise SystemExit(__doc__)
    mode, stage = sys.argv[1:]
    games, seed = STAGES[stage]
    out = RUN / "out" / stage
    out.mkdir(parents=True, exist_ok=True)
    if mode == "run" and (out / "match.pgn").exists():
        raise SystemExit("this stage already has games: a stage is played once")
    os.environ["JDK_JAVA_OPTIONS"] = HEAP
    build = fcm.build_arguments
    fcm.build_arguments = lambda *a, **k: uneven(build(*a, **k), out)
    jar = str(RUN / "assets" / "engine-uci-0.8.1.jar")
    argv = ["--new", jar, "--old", jar, "--games", str(games), "--seed", str(seed), "--tc", " vs ".join(CLOCKS),
            "--concurrency", "6", "--engine-threads", "1", "--openings-file", str(RUN / "assets" / "noob_3moves.epd"),
            "--opening-order", "random", f"--new-jvm-arg={JVM}", f"--old-jvm-arg={JVM}", "--no-postprocess",
            "--log-path", str(out / "match.log"), "--pgn-path", str(out / "match.pgn")]
    for option in OPTIONS:
        argv += ["--new-option", option, "--old-option", option]
    if mode == "prepare":
        argv += ["--prepare-only", "--argument-manifest-path", str(out / "arguments.json"),
                 "--provenance-path", str(out / "provenance-prepared.json")]
    else:
        argv += ["--expected-argument-manifest-path", str(out / "arguments.json"),
                 "--expected-provenance-path", str(out / "provenance-prepared.json"),
                 "--provenance-path", str(out / "provenance.json")]
    return fcm.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
