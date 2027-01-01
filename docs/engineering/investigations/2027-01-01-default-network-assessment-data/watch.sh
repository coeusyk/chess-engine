#!/usr/bin/env bash
# Stops a running match at its limit of time, or at a fault that decides its verdict. Started by run_match.sh. Never prints a score.
#   bash watch.sh NAME LIMIT_SECONDS
# The stop ends the process tree of this match's own cutechess-cli.exe, found by the PGN path in its command line, as in watch_match.sh of 2026-12-22. It is noted
# only when it succeeded and is tried again otherwise. For the match of the networks a fault is a crash, a stall, an illegal move or more than 10 losses on time. In
# an external block an opponent can have faults without ending the block, so only the time is watched there.
set -u
run=$(cd "$(dirname "$0")" && pwd) name=$1 limit=$2; m=$run/$name ops=$run/$name-ops log=$run/$name/match.log
stop_match() {
  VEX_MATCH_PGN=$(wslpath -w "$m")'\match.pgn' WSLENV=VEX_MATCH_PGN "$VEX_PWSH" -NoProfile -Command '$p = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "cutechess-cli.exe" -and "$($_.CommandLine)".IndexOf($env:VEX_MATCH_PGN, [StringComparison]::OrdinalIgnoreCase) -ge 0 }); if ($p.Count -ne 1) { "found $($p.Count) processes, nothing stopped"; exit 1 }; taskkill /PID $p[0].ProcessId /T /F; exit $LASTEXITCODE' &&
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $1" >> "$ops/stop-requested.txt"
}
began=$SECONDS
while sleep 20; do
  [ -e "$log" ] || { began=$SECONDS; continue; }
  [ ! -e "$ops/stop-requested.txt" ] || exit 0
  if [ $((SECONDS - began)) -ge "$limit" ]; then echo "LIMIT: $limit seconds"; stop_match "limit of $limit seconds"; continue; fi
  case $name in sprt*|rehearsal-match|rehearsal-stop)
    fatal=$(grep -cE "disconnects|connection stalls|illegal move" "$log"); late=$(grep -c "loses on time" "$log")
    if [ "$fatal" -gt 0 ] || [ "$late" -gt 10 ]; then echo "FAULT: $fatal fatal, $late on time"; stop_match "fault: $fatal fatal, $late on time"; fi;;
  esac
done
