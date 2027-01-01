#!/bin/bash
# Start-up, peak memory, the cost of tables and the growth of the retained heap: the new jar against v0.9.0 in one native Windows session. The frame is native_session.sh of
# 2026-12-23-h512-s8a-production-qualification-data. It is a check of the release and needs the frozen candidate and the owner's word.
#   flock -x "$VEX_LOCK" bash memory_session.sh RUN_DIR N
# RUN_DIR is the run folder of prepare_run.sh. VEX_PWSH names the Windows PowerShell executable and VEX_PYTHON_WIN the Windows Python as a Windows path.
# JAVA_HOME_WIN is the JDK as a Windows path. It is put first on the path, so mem-series.ps1 and heap_growth.py use the same Java.
set -eu
run=$1 out=$1/memory/session-$2
here=$(cd "$(dirname "$0")" && pwd)
quiet=$here/../2026-12-22-h512-output-heads-data/quiet_host.py
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/session.txt"; }

if [ "${3:-}" != inside ]; then
  [ ! -e "$out" ] || { echo "session $2 already exists" >&2; exit 2; }
  mkdir -p "$run/memory"; mkdir "$out"
  bash "$run/verify_run.sh" || { stamp "a file is not the registered one"; exit 3; }
  python3 "$quiet" check > "$out/quiet-check.txt" || { stamp "host not quiet, nothing started"; cat "$out/quiet-check.txt"; exit 4; }
  stamp "host quiet for 60 s"
  code=0
  python3 "$quiet" record "$out/wsl-busy.jsonl" -- python3 "$run/tools/run_with_monitor.py" --out-dir "$out/monitor" --min-free-mib 4096 -- \
    bash "$0" "$run" "$2" inside || code=$?
  stamp "session ended with status $code"
  # 97 is the host gate of run_with_monitor.py, before any engine starts. Everything else can be the engine, so it is not void and not repeated unexplained.
  [ "$code" != 97 ] || { echo "VOID: the host gate failed, nothing was measured" | tee "$out/verdict.txt"; exit 97; }
  [ "$code" = 0 ] || { echo "HELD: a step failed with status $code. The last lines of session.txt and of the consoles name it. A failure of new without a shown external cause counts as an engine fault (section 5), and the session is not repeated before the cause is written down" | tee "$out/verdict.txt"; exit "$code"; }
  python3 "$quiet" judge "$out/monitor" "$out/wsl-busy.jsonl" > "$out/host.json" || { echo "VOID: the host was disturbed" | tee "$out/verdict.txt"; exit 5; }
  status=0
  python3 "$here/memory_variants.py" report "$out" | tee "$out/verdict.txt"; [ "${PIPESTATUS[0]}" = 0 ] || status=1
  python3 "$here/heap_growth.py" report "$out/heap" | tee "$out/verdict-heap.txt"; [ "${PIPESTATUS[0]}" = 0 ] || status=1
  exit "$status"
fi

python3 "$here/memory_variants.py" variants "$out" > "$out/groups.txt"
cd "$run"
s=memory/session-$2
native() { "$VEX_PWSH" -NoProfile -Command "\$env:PATH='$JAVA_HOME_WIN\\bin;'+\$env:PATH; $1; exit \$LASTEXITCODE" < /dev/null; }
while read -r group rounds <&3; do
  native "./mem-series.ps1 -Variants $s/$group.json -OutFile $s/$group-results.json -Rounds $rounds" > "$s/$group-console.txt" 2>&1
  stamp "$group done"
done 3< "$out/groups.txt"
# Two runs of each build and evaluator, old and new in turn, about five minutes each.
for round in 1 2; do
  order="old new"; [ "$round" = 1 ] || order="new old"
  for evaluator in classical network; do
    for build in $order; do
      native "& '$VEX_PYTHON_WIN' -I heap_growth.py run . $s/heap '$JAVA_HOME_WIN' $build-$evaluator-r$round" >> "$s/heap-console.txt" 2>&1
      stamp "heap $build $evaluator $round done"
    done
  done
done
