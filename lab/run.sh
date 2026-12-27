#!/usr/bin/env bash
# One shard ($SHARD = 0..5): the measured bounds of lab/trace2.py. Results go to lab-out/.
# The first accounting run used: python3 lab/trace.py "$SHARD" 4 "lab-out/trace-$SHARD.jsonl" (commit 995406bd).
set -euo pipefail
python3 lab/trace2.py "$SHARD" 6 "lab-out/oracle-$SHARD.jsonl"
