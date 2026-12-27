#!/usr/bin/env bash
# Study f1-blocked-by-mates. $SHARD is a name from lab/shards.json. Results go to lab-out/.
set -euo pipefail
mkdir -p lab-out
stockfish() { sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null; }
case "$SHARD" in
  sig) bash lab/signature.sh ;;
  screen-*) stockfish; python3 lab/f1.py screen "${SHARD#screen-}" 6 ;;
  depth-*) python3 lab/f1.py depth "${SHARD#depth-}" ;;
  zz) stockfish; python3 lab/f1.py zz ;;
  suite-*) bash lab/suite.sh ;;
esac
