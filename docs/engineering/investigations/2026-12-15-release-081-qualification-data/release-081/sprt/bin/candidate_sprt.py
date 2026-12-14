#!/usr/bin/env python3
"""Cumulative release SPRT of the proposed v0.8.1 candidate against the published v0.8.0, native Windows
(owner approval 2026-12-15, overnight batch).

    candidate_sprt.py prepare   write the argument manifest and the prepared provenance, launch nothing
    candidate_sprt.py run       launch sprt_linux.py on native Windows against the prepared manifest

New is assets/candidate-bfc4afe.jar (local integration bfc4afe: develop f6cc87f plus #475 7c1570d, built by
`mvn -B clean verify`, SHA-256 fd9e0884...5c60). Old is assets/base-v080.jar, the engine-uci-0.8.0.jar asset of the
v0.8.0 release, checked against its published .sha256 (d14ddf35...d7ed, source f0f80cf); it is not a rebuild.
SPRT elo0 0, elo1 5, alpha 0.05, beta 0.05, at most 10,000 games, 5+0.05, Threads 1 on both sides, concurrency 6,
the release-comparison book noob_3moves.epd (SHA-256 2011193b...3347, as in the v0.7.0 cumulative comparison),
random opening order with the fresh seed below, -repeat (paired openings), identical option lists on both sides,
the one-sided resign rule and the existing draw rule. The tools in bin/ are the git objects of develop f6cc87f.
Tool locations come from the environment (VEX_PYTHON_WIN, VEX_PWSH, JAVA, CUTECHESS); paths are derived from this file.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

RUN_WSL = pathlib.Path(__file__).resolve().parent.parent
RUN_WIN = subprocess.run(["wslpath", "-w", str(RUN_WSL)], capture_output=True, text=True, check=True).stdout.strip()
PWSH = os.environ["VEX_PWSH"]
RUN = {"tag": "release081", "seed": 20261233}
MAX_GAMES = 10000
# Threads=1 is sent explicitly by --engine-threads 1 (option.Threads=1 on both sides).
OPTIONS = ("Hash=16", "PawnHashSize=1", "MultiPV=1", "Contempt=0", "OwnBook=false", "SyzygyOnline=false",
           "EvalType=Classical")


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
  --new '{w}\assets\candidate-bfc4afe.jar' --old '{w}\assets\base-v080.jar' --tag {RUN["tag"]} `
  --elo0 0 --elo1 5 --alpha 0.05 --beta 0.05 --max-games {MAX_GAMES} `
  --tc 5+0.05 --concurrency 6 --engine-threads 1 `
  --openings-file '{w}\assets\noob_3moves.epd' --opening-order random --seed {RUN["seed"]} `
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
