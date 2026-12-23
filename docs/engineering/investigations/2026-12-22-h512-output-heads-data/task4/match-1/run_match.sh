#!/usr/bin/env bash
# Plays the prepared match once, under one exclusive reservation and the quiet-host rules of section 6 of the plan.
# The match needs the owner's explicit word. This file is not that word.
#   VEX_LOCK, LEDGER, VEX_PWSH, JAVA, CUTECHESS set, working directory = the folder that holds tools/:
#   bash run_match.sh RUN_DIR DATA_DIR      RUN_DIR: WSL path of the run folder. DATA_DIR: the data folder of this experiment
# Exit status 4: other work was seen, nothing started. 97: the host gate failed, nothing started. A match counts as played once its log or
# PGN exists. A start that was refused before that is kept in a folder of its own and does not use up the match.
# Start watch_match.sh beside it. It applies the limit of 8 hours and the stop for faults.
set -u
run=$1 data=$2 match=$1/match-1 ops=$1/match-1-ops
if [ "${3:-}" != inside ]; then
  if [ -e "$match/match.pgn" ] || [ -e "$match/match.log" ]; then echo "REFUSED: this match was run already"; exit 3; fi
  if [ -e "$ops" ]; then
    old=$ops-refused-$(date -u +%Y%m%dT%H%M%SZ)
    mv "$ops" "$old"
    [ -e "$match/monitor" ] && mv "$match/monitor" "$old/"
  fi
  mkdir -p "$ops"
  date -u +"requested %Y-%m-%dT%H:%M:%SZ" | tee "$ops/session.txt"
  python3 "$data/reserve.py" x cpu "match 1: h512_s8_a against s512_base" -- bash "$0" "$run" "$data" inside
  code=$?
  date -u +"released %Y-%m-%dT%H:%M:%SZ exit $code" | tee -a "$ops/session.txt"
  echo "$code" > "$ops/exit.txt"  # also after a refused start, so that watch_match.sh ends
  exit "$code"
fi
python3 "$data/quiet_host.py" check | tee "$ops/quiet-check.txt"
[ "${PIPESTATUS[0]}" -eq 0 ] || exit 4
VEX_MATCH_DIR=$(wslpath -w "$run")
export VEX_MATCH_DIR WSLENV="VEX_MATCH_DIR:JAVA:CUTECHESS"
python3 "$data/quiet_host.py" record "$ops/wsl-busy.jsonl" -- \
  python3 tools/run_with_monitor.py --out-dir "$match/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$match/launch.ps1")"
