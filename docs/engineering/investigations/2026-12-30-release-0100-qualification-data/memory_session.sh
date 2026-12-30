#!/bin/bash
# Start-up, memory, growth and the cost of tables: the new jar against v0.9.0 in one native Windows session. The frame is native_session.sh of
# 2026-12-23-h512-s8a-production-qualification-data. It is a check of the release and needs the frozen candidate and the owner's word.
#   flock -x "$VEX_LOCK" bash memory_session.sh RUN_DIR N
# RUN_DIR is on a Windows drive and holds new.jar, old.jar, empyrean-1.nnue, tables/, mem-series.ps1 of 2026-12-19, tools/ (run_with_monitor.py and
# what it imports) and SHA256SUMS of all of them. VEX_PWSH names the Windows PowerShell executable.
set -eu
run=$1 out=$1/memory/session-$2
here=$(cd "$(dirname "$0")" && pwd)
quiet=$here/../2026-12-22-h512-output-heads-data/quiet_host.py
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/session.txt"; }

if [ "${3:-}" != inside ]; then
  [ ! -e "$out" ] || { echo "session $2 already exists" >&2; exit 2; }
  mkdir -p "$out"
  (cd "$run" && sha256sum -c --quiet SHA256SUMS) || { stamp "a file is not the registered one"; exit 3; }
  python3 "$quiet" check > "$out/quiet-check.txt" || { stamp "host not quiet, nothing started"; cat "$out/quiet-check.txt"; exit 4; }
  stamp "host quiet for 60 s"
  code=0
  python3 "$quiet" record "$out/wsl-busy.jsonl" -- python3 "$run/tools/run_with_monitor.py" --out-dir "$out/monitor" --min-free-mib 4096 -- \
    bash "$0" "$run" "$2" inside || code=$?
  stamp "session ended with status $code"
  [ "$code" = 0 ] || { echo "VOID: the session did not finish" | tee "$out/verdict.txt"; exit "$code"; }
  python3 "$quiet" judge "$out/monitor" "$out/wsl-busy.jsonl" > "$out/host.json" || { echo "VOID: the host was disturbed" | tee "$out/verdict.txt"; exit 5; }
  python3 "$here/memory_variants.py" report "$out" | tee "$out/verdict.txt"
  exit "${PIPESTATUS[0]}"
fi

python3 "$here/memory_variants.py" variants "$out" > "$out/groups.txt"
cd "$run"
s=memory/session-$2
while read -r group rounds <&3; do
  "$VEX_PWSH" -NoProfile -File mem-series.ps1 -Variants "$s/$group.json" -OutFile "$s/$group-results.json" -Rounds "$rounds" -TimeoutSeconds 180 \
    > "$s/$group-console.txt" 2>&1 < /dev/null
  stamp "$group done"
done 3< "$out/groups.txt"
