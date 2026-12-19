#!/bin/bash
# The informational 200-game match of revision 5. Verifies FROZEN.sha256, refuses to run beside another engine or Java
# process, then starts under the host preflight (30 one-second samples, mean CPU at most 15 percent, at least
# 8,192 MiB free) and the pressure monitor. A failed preflight exits 97 and plays nothing. Hard stop, for a hung host
# or the session deadline only (it does not look at the score): 3 hours after the first game, or at STOP_EPOCH
# (seconds since the epoch, 4:45 AM IST on 2026-12-20), whichever comes first. A stopped run is void.
# Adapted from own-network-20261218/launch.sh; env.sh is that folder's file, copied unchanged.
set -u
R="$(cd "$(dirname "$0")" && pwd)"; cd "$R"; . ./env.sh
STOP_EPOCH=1797722100
test ! -e out/match.pgn && test ! -e out/match.log || { echo "a match was already played here"; exit 14; }
sha256sum -c FROZEN.sha256 > out/frozen-check.txt || { echo "frozen files changed"; exit 10; }
if /mnt/c/Windows/System32/tasklist.exe /NH /FO CSV | grep -iqE '"(javaw?|cutechess[^"]*|stockfish[^"]*)\.exe'; then
  echo "another engine or Java process is running"; exit 13
fi
python3 -B bin/run_with_monitor.py --out-dir "out/monitor" --min-free-mib 8192 --process-top 10 --process-interval 60 -- python3 -B bin/screen.py run > out/launch.out 2>&1 &
WPID=$!
first=""; stopping=""
while kill -0 $WPID 2>/dev/null; do
  if [ -z "$first" ] && grep -qs "Started game" out/match.log; then first=$(date +%s); echo "first game at $(date -u +%FT%TZ)" >> out/watch.out; fi
  now=$(date +%s)
  if [ -z "$stopping" ] && { [ $now -ge $STOP_EPOCH ] || { [ -n "$first" ] && [ $(( now - first )) -gt 10800 ]; }; }; then
    stopping=1; echo "hard stop at $(date -u +%FT%TZ)" >> out/watch.out; python3 -B bin/match_stop.py out/match.log >> out/watch.out 2>&1
  fi
  sleep 10
done
wait $WPID; RC=$?
echo "wrapper exited $RC at $(date -u +%FT%TZ)" >> out/watch.out
exit $RC
