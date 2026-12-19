#!/bin/bash
# One registered external match of Empyrean I: step 5 of docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md,
# run under revision 6 of the reliability plan. Usage: launch.sh ENGINE SEED, either chess22k-1.14 176428391 or
# carballo-1.8 208731649. Verifies FROZEN.sha256 and refuses to run beside another engine or Java process. Prepares the
# argument manifest (the launcher refuses if the evaluator check could not replay the match's own settings), runs a UCI
# handshake of every engine as the manifest starts it, then plays under the host preflight (30 one-second samples, mean
# CPU at most 15 percent, at least 8,192 MiB free) and the pressure monitor. A failed preflight exits 97 and plays
# nothing. Hard stop, for a hung host or the session deadline only (it does not look at the score): 1 hour after the
# first game, or at STOP_EPOCH (10:17 AM IST on 2026-12-20), whichever comes first. A stopped run is void. The evaluator
# check runs on the games afterwards. env.sh is the internal match folder's file, copied unchanged.
set -u
E="${1:?engine}"; S="${2:?seed}"
case "$E:$S" in chess22k-1.14:176428391|carballo-1.8:208731649) ;; *) echo "not a registered engine and seed"; exit 11;; esac
R="$(cd "$(dirname "$0")" && pwd)"; cd "$R"; . ./env.sh
export VEX_EXTERNAL_ENGINES="$(wslpath -w "$R/../../external-engines")"
export WSLENV="$WSLENV:VEX_EXTERNAL_ENGINES"
PY="$(wslpath -u "$VEX_PYTHON_WIN")"
STOP_EPOCH=1797742020
O="out-$E"
test ! -e "$O/match.pgn" && test ! -e "$O/match.log" || { echo "this match was already played here"; exit 14; }
mkdir -p "$O"
sha256sum -c FROZEN.sha256 > "$O/frozen-check.txt" || { echo "frozen files changed"; exit 10; }
if /mnt/c/Windows/System32/tasklist.exe /NH /FO CSV | grep -iqE '"(javaw?|cutechess[^"]*|stockfish[^"]*)\.exe'; then
  echo "another engine or Java process is running"; exit 13
fi
ARGS=(--engine "$E" --vex-profile empyrean-1-v8 --vex assets/vex-v8-e5db07c7-bundled.jar --games 100 --seed "$S"
      --log-path "$O/match.log" --pgn-path "$O/match.pgn")
"$PY" -B bin/external_match.py "${ARGS[@]}" --provenance-path "$O/provenance-prepared.json" \
  --argument-manifest-path "$O/arguments-prepared.json" --prepare-only > "$O/prepare.out" 2>&1 || { echo "prepare refused"; exit 15; }
"$PY" -B bin/handshake.py "$O/arguments-prepared.json" > "$O/handshake.txt" 2>&1 || { echo "handshake failed"; exit 16; }
python3 -B bin/run_with_monitor.py --out-dir "$O/monitor" --min-free-mib 8192 --process-top 10 --process-interval 60 -- \
  "$PY" -B bin/external_match.py "${ARGS[@]}" --provenance-path "$O/provenance.json" \
  --argument-manifest-path "$O/arguments.json" > "$O/launch.out" 2>&1 &
WPID=$!
first=""; stopping=""
while kill -0 $WPID 2>/dev/null; do
  if [ -z "$first" ] && grep -qs "Started game" "$O/match.log"; then first=$(date +%s); echo "first game at $(date -u +%FT%TZ)" >> "$O/watch.out"; fi
  now=$(date +%s)
  if [ -z "$stopping" ] && { [ $now -ge $STOP_EPOCH ] || { [ -n "$first" ] && [ $(( now - first )) -gt 3600 ]; }; }; then
    stopping=1; echo "hard stop at $(date -u +%FT%TZ)" >> "$O/watch.out"; python3 -B bin/match_stop.py "$O/match.log" >> "$O/watch.out" 2>&1
  fi
  sleep 10
done
wait $WPID; RC=$?
echo "wrapper exited $RC at $(date -u +%FT%TZ)" >> "$O/watch.out"
if [ -s "$O/match.pgn" ] && [ -s "$O/arguments.json" ]; then
  "$PY" -B bin/evaluator_check.py --manifest "$O/arguments.json" --pgn "$O/match.pgn" > "$O/evaluator-check.txt" 2>&1
  echo "evaluator check exited $? at $(date -u +%FT%TZ)" >> "$O/watch.out"
fi
exit $RC
