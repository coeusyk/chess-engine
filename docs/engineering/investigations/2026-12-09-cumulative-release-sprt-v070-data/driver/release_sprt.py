#!/usr/bin/env python3
"""Cumulative strength SPRT, develop (c2ea26d) against the published v0.7.0 jar, native Windows.

    release_sprt.py prepare   write the argument manifest and the prepared provenance, launch nothing
    release_sprt.py run       launch sprt_linux.py on native Windows against the prepared manifest

New is develop (assets/develop.jar, SHA-256 fd708479...63ee, built from develop c2ea26d), old is the published v0.7.0 jar
(assets/v0.7.0.jar, SHA-256 6897300d...a574e, the release asset). SPRT elo0 0, elo1 5, alpha 0.05, beta 0.05, at most
10,000 games, 5+0.05, one thread each, concurrency 6, noob_3moves.epd, random opening order with seed 20261209 fixed
before the run, -repeat (paired openings), identical option lists on both sides (Hash 16, PawnHashSize 1, MultiPV 1,
Contempt 0, OwnBook false, SyzygyOnline false, EvalType Classical). The host preflight, the pressure monitor and the
8,192 MiB start floor are run_with_monitor.py around `run`; the 7 h hard stop is the watcher in launch.sh, which writes
the stop file of out/match.log (the graceful stop of sprt_linux.py). Tool locations come from the environment
(VEX_PYTHON_WIN, VEX_PWSH, JAVA, CUTECHESS); paths are derived from this file's location.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

RUN_WSL = pathlib.Path(__file__).resolve().parent.parent
RUN_WIN = subprocess.run(["wslpath", "-w", str(RUN_WSL)], capture_output=True, text=True, check=True).stdout.strip()
PWSH = os.environ["VEX_PWSH"]
SEED = 20261209
MAX_GAMES = 10000
OPTIONS = ("Hash=16", "PawnHashSize=1", "MultiPV=1", "Contempt=0", "OwnBook=false", "SyzygyOnline=false", "EvalType=Classical")


def script(prepare: bool) -> str:
    w = RUN_WIN
    tail = (f"--prepare-only --argument-manifest-path '{w}\\out\\arguments.json' --provenance-path '{w}\\out\\provenance-prepared.json'"
            if prepare else
            f"--expected-argument-manifest-path '{w}\\out\\arguments.json' --provenance-path '{w}\\out\\provenance.json'")
    new_opts = " ".join(f"--new-option {o}" for o in OPTIONS)
    old_opts = " ".join(f"--old-option {o}" for o in OPTIONS)
    return rf"""
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Set-Location '{w}'
$env:JDK_JAVA_OPTIONS = '-Xms256m -Xmx512m -XX:-UsePerfData'
& $env:VEX_PYTHON_WIN '{w}\bin\sprt_linux.py' `
  --new '{w}\assets\develop.jar' --old '{w}\assets\v0.7.0.jar' --tag release-v070 `
  --elo0 0 --elo1 5 --alpha 0.05 --beta 0.05 --max-games {MAX_GAMES} `
  --tc 5+0.05 --concurrency 6 --engine-threads 1 `
  --openings-file '{w}\assets\noob_3moves.epd' --opening-order random --seed {SEED} `
  {new_opts} {old_opts} `
  --log-path '{w}\out\match.log' --pgn-path '{w}\out\match.pgn' `
  {tail}
exit $LASTEXITCODE
"""


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("prepare", "run"):
        raise SystemExit(__doc__)
    (RUN_WSL / "out").mkdir(parents=True, exist_ok=True)
    console = RUN_WSL / "out" / ("prepare-console.log" if mode == "prepare" else "console.log")
    with console.open("w", encoding="utf-8", buffering=1) as logf:
        return subprocess.Popen([PWSH, "-NoProfile", "-NonInteractive", "-Command", script(mode == "prepare")],
                                stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT, text=True).wait()


if __name__ == "__main__":
    raise SystemExit(main())
