#!/usr/bin/env bash
# Study f1-blocked-by-mates. $SHARD is a name from lab/shards.json. Results go to lab-out/.
# Round 1 (the commit before this one) ran sig, screen-*, depth-*, zz and suite-*.
set -euo pipefail
mkdir -p lab-out
stockfish() { sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null; }
case "$SHARD" in
  sig) bash lab/signature.sh ;;
  screen-*) stockfish; python3 lab/f1.py screen "${SHARD#screen-}" 6 ;;
  depth-*) python3 lab/f1.py depth "${SHARD#depth-}" ;;
  zz) stockfish; python3 lab/f1.py zz ;;
  suite-*) bash lab/suite.sh ;;
  again) stockfish; python3 lab/f2.py again ;;
  gomate) python3 lab/f2.py gomate ;;
  razor240) stockfish; python3 lab/f2.py razor240 ;;
  ply|s593-*) bash lab/round2.sh ;;
esac
