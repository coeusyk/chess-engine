#!/usr/bin/env bash
# Shards m0 to m5 measure the chosen move at every iteration and price it. The shard analyse reads lab/g1/results.
set -euo pipefail
if [ "$SHARD" = analyse ]; then
  python3 lab/g1/analyse.py lab/g1/match.pgn lab/g1/results lab-out
else
  python3 lab/g1/probe.py lab/g1/match.pgn "${SHARD#m}" 6 "lab-out/probe-$SHARD.jsonl"
fi
