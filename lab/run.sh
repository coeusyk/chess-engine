#!/usr/bin/env bash
# One shard ($SHARD = 0..5): the late-quiet bounds of lab/trace3.py. Results go to lab-out/.
# Earlier runs: python3 lab/trace.py "$SHARD" 4 ... (commit 995406bd), python3 lab/trace2.py "$SHARD" 6 ... (ac5b19fd).
set -euo pipefail
python3 lab/trace3.py "$SHARD" 6 "lab-out/late-$SHARD.jsonl"
