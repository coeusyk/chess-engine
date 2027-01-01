#!/bin/bash
# Stage 2 of the plan: one native Windows session, the network against Classical in the same jar. Started under one exclusive reservation:
#   python3 reserve.py x cpu "stage 2: native session N" -- bash native_session.sh RUN_DIR N
# RUN_DIR is on a Windows drive and holds engine-under-test.jar, h512_s8_a.nnue, mem-series.ps1 of 2026-12-19 and tools/ (native-bench-pairs.ps1,
# run_with_monitor.py and what it imports). VEX_PWSH names the Windows PowerShell executable.
#
# native-startup-memory.ps1, the registered start-up and memory script, can only select a network that the jar carries. mem-series.ps1 starts and
# reads the process in the same way and takes the network by file, so it measures both. Runs, search commands, Hash and medians are the registered ones.
set -eu
run=$1 out=$1/stage2/session-$2
here=$(cd "$(dirname "$0")" && pwd)
quiet=$here/../2026-12-22-h512-output-heads-data/quiet_host.py
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/session.txt"; }

if [ "${3:-}" != inside ]; then
  [ ! -e "$out" ] || { echo "session $2 already exists" >&2; exit 2; }
  mkdir -p "$out"
  stamp "lock acquired"
  (cd "$run" && sha256sum -c --quiet "$here/identities.SHA256SUMS") || { stamp "an artifact is not the pinned file"; exit 3; }
  python3 "$quiet" check > "$out/quiet-check.txt" || { stamp "host not quiet, nothing started"; cat "$out/quiet-check.txt"; exit 4; }
  stamp "host quiet for 60 s"
  code=0
  python3 "$quiet" record "$out/wsl-busy.jsonl" -- python3 "$run/tools/run_with_monitor.py" --out-dir "$out/monitor" --min-free-mib 4096 -- \
    bash "$0" "$run" "$2" inside || code=$?
  stamp "session ended with status $code, lock released next"
  exit $code
fi

python3 "$here/report_native.py" variants "$out"
cd "$run"
s=stage2/session-$2
ps() { "$VEX_PWSH" -NoProfile "$@"; }

ps -File tools/native-bench-pairs.ps1 -Variants "$s/pairs.json" -OutDir "$s/pairs" -Pairs 7 -Depth 13 -MinFreeMiB 4096 > "$s/pairs-console.txt" 2>&1
stamp "paired bench done"
ps -File mem-series.ps1 -Variants "$s/startup.json" -OutFile "$s/startup-results.json" -Rounds 10 > "$s/startup-console.txt" 2>&1
stamp "start-up done"
ps -File mem-series.ps1 -Variants "$s/peak.json" -OutFile "$s/peak-results.json" -Rounds 3 > "$s/peak-console.txt" 2>&1
stamp "peak memory done"
ps -File mem-series.ps1 -Variants "$s/series.json" -OutFile "$s/series-results.json" -Rounds 3 > "$s/series-console.txt" 2>&1
stamp "30-second series done"
ps -File mem-series.ps1 -Variants "$s/long.json" -OutFile "$s/long-results.json" -Rounds 2 -TimeoutSeconds 180 > "$s/long-console.txt" 2>&1
stamp "2-minute series done"
# Without the vector module. native-bench-pairs.ps1 always adds it, so these six benches are started directly, in alternating order.
for round in 1 2 3; do
  order="classical network"; [ $((round % 2)) = 1 ] || order="network classical"
  for side in $order; do
    args=""; [ "$side" = classical ] || args="--eval-type NNUE --eval-file h512_s8_a.nnue"
    echo "=== ROUND=$round SIDE=$side" >> "$s/no-vector.txt"
    ps -Command "& java -jar engine-under-test.jar --bench 13 $args 2>&1 | Out-String; exit \$LASTEXITCODE" >> "$s/no-vector.txt"
  done
done
stamp "benches without the vector module done"
