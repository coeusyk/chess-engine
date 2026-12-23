#!/bin/bash
# One native timing session of protocol-task4.md: paired bench, time per evaluation, memory. The native_session.sh of stage B with the
# networks of this task, inside the quiet-host check and the monitor of the plan. Started under one exclusive reservation:
#   python3 reserve.py x cpu "task 4: native session N" -- bash native_session_h512.sh RUN_DIR TOOLS_DIR N
# RUN_DIR is on a Windows drive and holds engine-under-test.jar, bench-classes/, the four networks and score-benchmark-positions.txt.
# TOOLS_DIR is the repository's tools folder, also on a Windows drive. VEX_PWSH names the Windows PowerShell executable.
set -eu
run=$1 tools=$2 out=$1/bench/session-$3
here=$(cd "$(dirname "$0")" && pwd)
stageb=$here/../../2026-12-21-vnue-v2-output-head-data/stage-b
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/session.txt"; }
w() { wslpath -w "$1"; }

if [ "${4:-}" != inside ]; then
  [ ! -e "$out" ] || { echo "session $3 already exists" >&2; exit 2; }
  mkdir -p "$out"
  stamp "lock acquired"
  for f in engine-under-test.jar s512_base.nnue s512_base-v2-ob8.nnue h512_s8_a.nnue h512_s1_a.nnue; do
    grep -qx "$(sha256sum "$run/$f" | cut -c1-64)  $f" "$here/networks.SHA256SUMS" || { stamp "$f is not the pinned file"; exit 3; }
  done
  python3 "$here/../quiet_host.py" check > "$out/quiet-check.txt" || { stamp "host not quiet, nothing started"; cat "$out/quiet-check.txt"; exit 4; }
  stamp "host quiet for 60 s"
  code=0
  python3 "$here/../quiet_host.py" record "$out/wsl-busy.jsonl" -- python3 "$tools/run_with_monitor.py" --out-dir "$out/monitor" --min-free-mib 4096 -- \
    bash "$0" "$run" "$tools" "$3" inside || code=$?
  stamp "session ended with status $code, lock released next"
  exit $code
fi

# PowerShell may refuse an unsigned script on a \\wsl.localhost path, so the memory script runs from the Windows drive.
cp "$stageb/native-memory.ps1" "$run/native-memory.ps1"
python3 - "$out/variants.json" "$(w "$run")" <<'EOF'
import json, sys
out, run = sys.argv[1:]
rows = [("s512", "s512_base"), ("s512v2", "s512_base-v2-ob8"), ("cand-s8", "h512_s8_a"), ("cand-s1", "h512_s1_a")]
json.dump([{"name": n, "jar": "..\\..\\engine-under-test.jar", "jvmArgs": [], "appArgs": ["--eval-type", "NNUE", "--eval-file", f"{run}\\{f}.nnue"]} for n, f in rows], open(out, "w"), indent=2)
EOF
"$VEX_PWSH" -NoProfile -File "$(w "$tools/native-bench-pairs.ps1")" -Variants "$(w "$out/variants.json")" \
  -OutDir "$(w "$out")\\pairs" -Pairs 7 -Depth 13 -MinFreeMiB 4096 > "$out/pairs-console.txt" 2>&1
stamp "paired bench done"

# The gates read the first two files. The third process compares the two candidates directly, for information.
score() {
  "$VEX_PWSH" -NoProfile -Command "java --add-modules jdk.incubator.vector -cp '$(w "$run/engine-under-test.jar");$(w "$run/bench-classes")' \
coeusyk.game.chess.core.eval.nnue.NnueScoreBenchmark '$1=$(w "$run/$1.nnue")' '$2=$(w "$run/$2.nnue")' \
'$(w "$run/score-benchmark-positions.txt")'; exit \$LASTEXITCODE" > "$out/score-$2-vs-$1.json" 2> "$out/score-$2-vs-$1.stderr.txt"
}
score s512_base h512_s8_a
score s512_base h512_s1_a
score h512_s1_a h512_s8_a
stamp "time per evaluation done"

"$VEX_PWSH" -NoProfile -Command "& '$(w "$run/native-memory.ps1")' -Jar '$(w "$run/engine-under-test.jar")' -OutFile '$(w "$out")\\memory.json' \
-Networks @('s512_base=$(w "$run/s512_base.nnue")', 'h512_s8_a=$(w "$run/h512_s8_a.nnue")', 'h512_s1_a=$(w "$run/h512_s1_a.nnue")'); exit \$LASTEXITCODE" \
  > "$out/memory-console.txt" 2>&1
stamp "memory done"
