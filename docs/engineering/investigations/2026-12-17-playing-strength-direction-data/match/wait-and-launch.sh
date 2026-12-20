#!/bin/bash
# Waits for a free host and then starts the match once. It never stops another program. Cancel: create the file CANCEL in this folder.
# Free means, for three checks in a row one minute apart: no java (javaw is allowed, the owner approved running beside that desktop application), Cute Chess or Stockfish process and at least 9,000 MiB free.
# launch.sh still runs the real host preflight. A failed preflight (97) plays nothing: its record is kept and the wait goes on.
set -u
R="$(cd "$(dirname "$0")" && pwd)"; cd "$R"
END=$(( $(date +%s) + 39600 )); ok=0; n=0
say() { echo "$(date -u +%FT%TZ) $*" >> out/waiter.log; }
say "waiter started, gives up after 11 hours"
while [ "$(date +%s)" -lt $END ]; do
  [ -e CANCEL ] && { say "cancelled by file"; exit 20; }
  L=$(/mnt/c/Windows/System32/tasklist.exe /NH /FO CSV)
  FREE=$("/mnt/c/Program Files/PowerShell/7/pwsh.exe" -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" | tr -d '\r')
  if [ -n "$L" ] && ! grep -iqE '"(java|cutechess[^"]*|stockfish[^"]*)\.exe' <<< "$L" && [ "${FREE:-0}" -ge 9000 ]; then ok=$((ok+1)); else ok=0; fi
  if [ $ok -ge 3 ]; then
    n=$((n+1)); say "host free ($FREE MiB), attempt $n"
    ./launch.sh; rc=$?
    say "launch.sh exited $rc"
    if [ $rc -eq 97 ] || [ $rc -eq 13 ]; then
      [ -d out/monitor ] && mv out/monitor "out/monitor-attempt-$n"; [ -e out/launch.out ] && mv out/launch.out "out/launch-attempt-$n.out"
      ok=0; sleep 300; continue
    fi
    exit $rc
  fi
  sleep 60
done
say "no free window, gave up"; exit 21
