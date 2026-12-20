#!/bin/bash
# The single 400-game match. Verifies FROZEN.sha256, refuses to run beside another engine, then starts under the host preflight
# (30 one-second samples, mean CPU at most 15 percent, at least 8,192 MiB free) and the pressure monitor. A failed preflight exits 97
# and plays nothing. Hard stop 2 h after the first game, for a hung host only: it does not look at the score, and a stopped run is void.
set -u
R="$(cd "$(dirname "$0")" && pwd)"; cd "$R"; . ./env.sh
test ! -e out/match.pgn && test ! -e out/match.log || { echo "a match was already played here"; exit 14; }
sha256sum -c FROZEN.sha256 > out/frozen-check.txt || { echo "frozen files changed"; exit 10; }
if /mnt/c/Windows/System32/tasklist.exe /NH /FO CSV | grep -iqE '"(javaw?|cutechess[^"]*|stockfish[^"]*)\.exe'; then echo "another engine process is running"; exit 13; fi
python3 -B bin/run_with_monitor.py --out-dir "out/monitor" --min-free-mib 8192 --process-top 10 --process-interval 60 -- python3 -B bin/screen.py run > out/launch.out 2>&1 &
WPID=$!
first=""; stopping=""
while kill -0 $WPID 2>/dev/null; do
  if [ -z "$first" ] && grep -qs "Started game" out/match.log; then first=$(date +%s); echo "first game at $(date -u +%FT%TZ)" >> out/watch.out; fi
  if [ -n "$first" ] && [ -z "$stopping" ] && [ $(( $(date +%s) - first )) -gt 7200 ]; then
    stopping=1; echo "hard stop at $(date -u +%FT%TZ)" >> out/watch.out; python3 -B bin/match_stop.py out/match.log >> out/watch.out 2>&1
  fi
  sleep 10
done
wait $WPID; RC=$?
echo "wrapper exited $RC at $(date -u +%FT%TZ)" >> out/watch.out
exit $RC
