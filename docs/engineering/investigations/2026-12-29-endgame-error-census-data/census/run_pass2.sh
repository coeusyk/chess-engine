#!/usr/bin/env bash
# usage: run_pass2.sh OUTDIR  -- snapshot the usable 5-man tables, then probe in 8 shards through the shared CPU slots
set -e
cd @WORK@/work/d
out=$1; mkdir -p "$out" "$out/tbsel"
for t in $(bash allow5.sh); do
  ln -sf @SHARED@/tb/men5/$t.rtbw "$out/tbsel/"
  ln -sf @SHARED@/tb/men5/$t.rtbz "$out/tbsel/"
done
for s in $(seq 0 7); do
  @SHARED@/bin/heavy @SHARED@/venv/bin/python -I pass2.py $s 8 "$out/s$s.jsonl" "$out/tbsel" > "$out/s$s.log" 2>&1 &
done
wait
ls "$out/tbsel" | sed 's/\..*//' | sort -u | tr '\n' ' ' > "$out/tables5.txt"
echo DONE > "$out/done"
