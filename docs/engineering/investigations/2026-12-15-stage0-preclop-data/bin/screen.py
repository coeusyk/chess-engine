#!/usr/bin/env python3
"""Fixed-count native Windows match of a run folder, settings in run.json next to bin/.

    screen.py prepare   write the argument manifest and the prepared provenance, launch nothing
    screen.py run       launch fixed_count_match.py on native Windows against the prepared manifest

run.json: {"tag", "seed", "games", "tc", "new_jar", "old_jar", "new_param_overrides" (optional)}, paths relative to
the run folder. Options are identical on both sides (Threads 1 by --engine-threads 1, Hash 16, Classical), concurrency
6, the pinned 8moves_v3.epd in assets/, random order, paired openings, the one-sided resign rule. The host preflight,
pressure monitor and start floor are run_with_monitor.py around `run`. Tool locations come from the environment
(VEX_PYTHON_WIN, VEX_PWSH, JAVA, CUTECHESS).
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

RUN_WSL = pathlib.Path(__file__).resolve().parent.parent
RUN_WIN = subprocess.run(["wslpath", "-w", str(RUN_WSL)], capture_output=True, text=True, check=True).stdout.strip()
PWSH = os.environ["VEX_PWSH"]
CFG = json.loads((RUN_WSL / "run.json").read_text(encoding="utf-8"))
OPTIONS = ("Hash=16", "PawnHashSize=1", "MultiPV=1", "Contempt=0", "OwnBook=false", "SyzygyOnline=false",
           "EvalType=Classical")


def win(rel: str) -> str:
    return RUN_WIN + "\\" + rel.replace("/", "\\")


def script(prepare: bool) -> str:
    w = RUN_WIN
    tail = (f"--prepare-only --argument-manifest-path '{w}\\out\\arguments.json' --provenance-path '{w}\\out\\provenance-prepared.json'"
            if prepare else
            f"--expected-argument-manifest-path '{w}\\out\\arguments.json' --provenance-path '{w}\\out\\provenance.json'")
    overrides = (f"--new-param-overrides '{win(CFG['new_param_overrides'])}'" if CFG.get("new_param_overrides") else "")
    new_opts = " ".join(f"--new-option {o}" for o in OPTIONS)
    old_opts = " ".join(f"--old-option {o}" for o in OPTIONS)
    return rf"""
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Set-Location '{w}'
$env:JDK_JAVA_OPTIONS = '-Xms256m -Xmx512m -XX:-UsePerfData'
& $env:VEX_PYTHON_WIN '{w}\bin\fixed_count_match.py' `
  --new '{win(CFG["new_jar"])}' --old '{win(CFG["old_jar"])}' {overrides} `
  --games {CFG["games"]} --seed {CFG["seed"]} --tc {CFG["tc"]} --concurrency 6 --engine-threads 1 `
  --openings-file '{w}\assets\8moves_v3.epd' --opening-order random `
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
