#!/usr/bin/env bash
# Plays one prepared match under one exclusive reservation, with the quiet-host check and the pressure monitor.
# The match needs the owner's explicit word. This file is not that word.
# run_match.sh of 2026-12-29-draw-rules-candidate-data with three changes. The run folder is verified before the match, again under the lock, and after the last
# game. The output of cutechess-cli, which shows the running score, goes to A-ops/console.txt and is not read before the judge has given its verdict. A second
# start beside an active one is refused.
#   QUIET_HOST, VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN, JAVA and CUTECHESS set:   bash run_match.sh A        (watch_match.sh beside it, judge_match.py after it)
# Exit 3: played already or active. 4: the host is not quiet, nothing started. 5: the checks on GitHub have not all passed, nothing started.
# 6: the run folder is not the prepared one, nothing started. 7: it was changed during the match. 97: the host gate failed, nothing started.
set -u
run=$(cd "$(dirname "$0")" && pwd) name=$1 m=$run/$1 ops=$run/$1-ops
case $name in A|B|C) ;; *) echo "usage: run_match.sh A|B|C"; exit 2;; esac
if [ "${2:-}" != inside ]; then
  if [ -e "$m/match.pgn" ] || [ -e "$m/match.log" ]; then echo "REFUSED: this match was run already"; exit 3; fi
  if [ -e "$ops" ] && [ ! -e "$ops/exit.txt" ]; then echo "REFUSED: a start of this match has not ended ($name-ops has no exit.txt)"; exit 3; fi
  if [ -e "$ops" ]; then old=$ops-refused-$(date -u +%Y%m%dT%H%M%SZ); mv "$ops" "$old"; [ -e "$m/monitor" ] && mv "$m/monitor" "$old/"; fi
  mkdir "$ops" || exit 3
  date -u +"requested %Y-%m-%dT%H:%M:%SZ" | tee "$ops/session.txt"
  # commits.txt holds the full SHA of the registration, of the candidate and of v0.9.0.
  GH_REPO=coeusyk/chess-engine python3 "$run/repo/tools/ci_gate.py" $(cat "$run/commits.txt") | tee "$ops/ci-gate.txt"
  if [ "${PIPESTATUS[0]}" -ne 0 ]; then echo 5 > "$ops/exit.txt"; echo "REFUSED: the checks have not all completed and passed"; exit 5; fi
  flock -x -w 600 "$VEX_LOCK" bash "$0" "$name" inside; code=$?
  date -u +"released %Y-%m-%dT%H:%M:%SZ exit $code" | tee -a "$ops/session.txt"; echo "$code" > "$ops/exit.txt"; exit "$code"
fi
bash "$run/verify_run.sh" || exit 6
python3 "$QUIET_HOST" check | tee "$ops/quiet-check.txt"; [ "${PIPESTATUS[0]}" -eq 0 ] || exit 4
export VEX_MATCH_DIR="$(wslpath -w "$run")" WSLENV="VEX_MATCH_DIR:JAVA:CUTECHESS:VEX_PYTHON_WIN"; cd "$run/repo"
python3 "$QUIET_HOST" record "$ops/wsl-busy.jsonl" -- python3 tools/run_with_monitor.py --out-dir "$m/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$m/launch.ps1")" > "$ops/console.txt" 2>&1; code=$?
[ ! -e "$m/match.log" ] || (cd "$m" && sha256sum match.log match.pgn provenance.json) > "$ops/evidence.sha256"
bash "$run/verify_run.sh" || { [ "$code" -ne 0 ] || code=7; }
exit "$code"
