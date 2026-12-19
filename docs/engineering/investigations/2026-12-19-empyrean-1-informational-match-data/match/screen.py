#!/usr/bin/env python3
"""Fixed-count native Windows match, settings in run.json next to bin/. NEW is the network side, OLD is Classical.

    screen.py prepare   write the argument manifest and the prepared provenance, launch nothing
    screen.py run       launch on native Windows against the prepared manifest and provenance
    screen.py nps       the same bench again into out/native-nps.txt, to be run under the host preflight
    screen.py bench     native --bench-raw 13 of both evaluators, three alternating rounds (node counts and NPS, no game)

Adapted from the run folder of the native screen of 2026-12-15. Tool locations come from the environment
(VEX_PYTHON_WIN, VEX_PWSH, JAVA, CUTECHESS). Both sides get the same jar, JVM settings and options except the evaluator.

Copied from own-network-20261218 for the informational match of revision 5 of the reliability plan. One change, to
meet the registered step 5 configuration: Hash 64 instead of 16. The network side keeps an
absolute EvalFile because nnue_preflight.py pins the loaded file's SHA-256 and refuses EvalType=NNUE without one; the
file is the same Empyrean I network the bundled jar carries (same SHA-256), so only the loading path differs.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

RUN_WSL = pathlib.Path(__file__).resolve().parent.parent
W = subprocess.run(["wslpath", "-w", str(RUN_WSL)], capture_output=True, text=True, check=True).stdout.strip()
CFG = json.loads((RUN_WSL / "run.json").read_text(encoding="utf-8"))
COMMON = ("Hash=64", "PawnHashSize=1", "MultiPV=1", "Contempt=0", "OwnBook=false", "SyzygyOnline=false")


def win(rel: str) -> str:
    return W + "\\" + rel.replace("/", "\\")


def script(mode: str) -> str:
    head = rf"""
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Set-Location '{W}'
$env:JDK_JAVA_OPTIONS = '{CFG["jvm"]}'
"""
    if mode in ("bench", "nps"):
        return head + rf"""
$ErrorActionPreference = 'Continue'
$java = Join-Path $env:JAVA 'bin\java.exe'
foreach ($r in 1..3) {{
  "== $r classical"; & $java --add-modules jdk.incubator.vector -jar '{win(CFG["jar"])}' --bench-raw 13 2>&1 | Select-String '^(Nodes searched|Time|NPS)' | % Line
  "== $r nnue"; & $java --add-modules jdk.incubator.vector -jar '{win(CFG["jar"])}' --bench-raw 13 --eval-type NNUE --eval-file '{win(CFG["net"])}' 2>&1 | Select-String '^(Nodes searched|Time|NPS)' | % Line
}}
"""
    new = [*COMMON, "EvalType=NNUE", f"EvalFile={win(CFG['net'])}", "StrictNnue=true"]
    old = [*COMMON, "EvalType=Classical"]
    opts = " ".join([f"--new-option '{o}'" for o in new] + [f"--old-option '{o}'" for o in old])
    tail = (rf"--prepare-only --argument-manifest-path '{W}\out\arguments.json' --provenance-path '{W}\out\provenance-prepared.json'"
            if mode == "prepare" else
            rf"--expected-argument-manifest-path '{W}\out\arguments.json' --expected-provenance-path '{W}\out\provenance-prepared.json' --provenance-path '{W}\out\provenance.json'")
    return head + rf"""
& $env:VEX_PYTHON_WIN -B '{W}\bin\no_adjudication_match.py' `
  --new '{win(CFG["jar"])}' --old '{win(CFG["jar"])}' `
  --games {CFG["games"]} --seed {CFG["seed"]} --tc {CFG["tc"]} --concurrency {CFG["concurrency"]} --engine-threads 1 `
  --openings-file '{win(CFG["book"])}' --opening-order random `
  {opts} --new-nnue-uuid '{CFG["net_uuid"]}' --new-nnue-sha256 '{CFG["net_sha256"]}' `
  --log-path '{W}\out\match.log' --pgn-path '{W}\out\match.pgn' `
  {tail}
exit $LASTEXITCODE
"""


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    names = {"prepare": "prepare-console.log", "run": "console.log", "bench": "native-bench.txt", "nps": "native-nps.txt"}
    if mode not in names:
        raise SystemExit(__doc__)
    with (RUN_WSL / "out" / names[mode]).open("w", encoding="utf-8", buffering=1) as logf:
        return subprocess.Popen([os.environ["VEX_PWSH"], "-NoProfile", "-NonInteractive", "-Command", script(mode)],
                                stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT, text=True).wait()


if __name__ == "__main__":
    raise SystemExit(main())
