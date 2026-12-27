#!/usr/bin/env bash
# One shard ($SHARD = 0..3): the call accounting of lab/trace.py. Results go to lab-out/.
set -euo pipefail
python3 lab/trace.py "$SHARD" 4 "lab-out/trace-$SHARD.jsonl"
