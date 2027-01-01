#!/bin/bash
# Stage 4 from the first block to the verdict. Needs the owner's word for stage 4. This file is not that word.
#   bash campaign.sh with|without        from the run folder, environment as for run_match.sh and verdict.sh
# Plays every block once in the registered order. A void block is repeated once at once. It stops at a HELD block, at a second void one, at any other refusal, and when
# it has run for 8 hours. Started again, it goes on behind the blocks that have a verdict. No score is shown before the end.
set -u
run=$(cd "$(dirname "$0")" && pwd); cd "$run"
here=repo/docs/engineering/investigations/2027-01-01-default-network-assessment-data
case ${1:-} in with|without) ;; *) echo "usage: campaign.sh with|without" >&2; exit 2;; esac
wanted="RUN stage 4 $1 h512_s8_a"
[ "$(python3 "$here/decide.py" . | head -1)" = "$wanted" ] || { echo "REFUSED: the results so far do not lead to: $wanted"; python3 "$here/decide.py" .; exit 2; }
state() { head -1 "$1-ops/verdict.txt" 2>/dev/null | grep -oE '^(VOID|HELD)|: valid' | tr -d ': '; }
play() {
  case $(state "$1") in
    "") bash run_match.sh "$1" && code=0 || code=$?
        case $code in 2|3|4|5|6|97) [ -e "$1/match.log" ] || { echo "STOP: $1 did not start (exit $code)"; exit 4; };; esac
        bash verdict.sh "$1" > /dev/null || true;;
    HELD) bash verdict.sh "$1" > /dev/null || true;;  # a cause may have been written down since
  esac
  echo "$1 $(state "$1")"
}
for name in $(python3 "$here/matches.py" blocks "$1" | cut -d' ' -f1); do
  [ $SECONDS -lt 28800 ] || { echo "STOP: 8 hours"; exit 5; }
  play "$name"
  if [ "$(state "$name")" = VOID ]; then name=$name-2; play "$name"; fi
  [ "$(state "$name")" = valid ] || { echo "STOP: $name"; cat "$name-ops/verdict.txt"; exit 3; }
done
bash verdict.sh external "$1"
