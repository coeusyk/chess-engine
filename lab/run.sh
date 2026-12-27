#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Results go to lab-out/.
set -euo pipefail
mkdir -p lab-out
case "$SHARD" in
  sig) python3 lab/requal.py sig ;;
  depth) python3 lab/requal.py depth ;;
  ctx-*) python3 lab/requal.py ctx "${SHARD#ctx-}" 3 ;;
  screen-*)
    sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null
    python3 lab/requal.py screen "${SHARD#screen-}" 6 ;;
esac
