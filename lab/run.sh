#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json) of the multicut study. Results go to lab-out/.
set -euo pipefail
case "$SHARD" in
  sig) python3 lab/mc.py sig ;;
  depth-*) python3 lab/mc.py depth "${SHARD#depth-}" ;;
  screen-*) sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null
    python3 lab/mc.py screen "${SHARD#screen-}" 3 ;;
  audit-*) python3 lab/mc.py audit "${SHARD#audit-}" 13 ;;
  suite) bash lab/suite.sh ;;
esac
