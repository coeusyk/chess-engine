#!/usr/bin/env bash
# Watches the running match for its end, for faults and for the 8-hour limit. Never prints a score. As in stage B.
# At the limit, and at a fault that makes the match invalid, it carries out the registered stop: the process tree of this match's own
# cutechess-cli.exe, found by the PGN path in its command line. The stop is noted only when it succeeded, and is tried again otherwise.
# The start time is that of the passed host gate.
#   VEX_PWSH set:  bash watch_match.sh RUN_DIR gain|classical      SESSION_END (epoch seconds, optional): the end of the approved session
set -u
match=$1/$2 ops=$1/$2-ops
log=$match/match.log
stop_match() {
  VEX_MATCH_PGN=$(wslpath -w "$match")'\match.pgn' WSLENV=VEX_MATCH_PGN "$VEX_PWSH" -NoProfile -Command '$p = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "cutechess-cli.exe" -and "$($_.CommandLine)".IndexOf($env:VEX_MATCH_PGN, [StringComparison]::OrdinalIgnoreCase) -ge 0 }); if ($p.Count -ne 1) { "found $($p.Count) processes, nothing stopped"; exit 1 }; taskkill /PID $p[0].ProcessId /T /F; exit $LASTEXITCODE' &&
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $1" >> "$ops/stop-requested.txt"
}
start=""
while [ ! -e "$ops/exit.txt" ]; do
  [ -z "$start" ] && [ -e "$match/monitor/pressure.jsonl" ] && start=$(stat -c %Y "$match/monitor/preflight.json")
  if [ -e "$log" ] && [ ! -e "$ops/stop-requested.txt" ]; then
    fatal=$(grep -cE "disconnects|connection stalls|illegal move" "$log")
    late=$(grep -c "loses on time" "$log")
    if [ "$fatal" -gt 0 ] || [ "$late" -gt 10 ]; then
      echo "FAULT: $fatal crash, stall or illegal move lines, $late losses on time"; stop_match "fault: $fatal fatal, $late on time"
    elif [ -n "$start" ] && [ $(( $(date +%s) - start )) -ge 28800 ]; then
      echo "LIMIT: 8 hours reached"; stop_match "8-hour limit"
    elif [ -n "${SESSION_END:-}" ] && [ "$(date +%s)" -ge "$SESSION_END" ]; then
      echo "LIMIT: end of the approved session"; stop_match "end of the approved session, incomplete"
    fi
  fi
  sleep 20
done
echo "ENDED: exit $(cat "$ops/exit.txt"), games finished $(grep -c '^Finished game' "$log" 2>/dev/null), losses on time $(grep -c 'loses on time' "$log" 2>/dev/null)"
