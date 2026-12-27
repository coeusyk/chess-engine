#!/usr/bin/env bash
# One shard ($SHARD, "1".."6"): the registered known-mate set at 1,000,000 nodes, both evaluators, for the reference,
# the read-only quiescence probe and the fail low that stores no new move. 24 slices over the six shards.
# (The study of repeated work, lab/study.py, was run by the run.sh of the earlier commits of this branch.)
set -euo pipefail
export NET=networks/empyrean-1/empyrean-1.nnue
STEP1=docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py
export STEP1
printf '%s\n' 0 1 2 3 | xargs -P 4 -I{} bash -c '
  i=$(( (SHARD - 1) * 4 + {} ))
  for name in ref qprobe fail_none; do
    case $name in
      ref) opts="" ;;
      qprobe) opts="-Dlab.qprobe=true" ;;
      fail_none) opts="-Dlab.faillow=none" ;;
    esac
    for ev in classical nnue; do
      JAVA_TOOL_OPTIONS="$opts" python3 lab/mates.py "$STEP1" lab-jars/cand.jar "$NET" lab/mates.tsv "$ev" "$i" 24 1000000 \
        "lab-out/mates-$name-$ev-$i.jsonl"
    done
  done'
wc -l lab-out/mates-*.jsonl | tail -1
