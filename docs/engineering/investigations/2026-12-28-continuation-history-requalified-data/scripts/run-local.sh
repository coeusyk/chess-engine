#!/usr/bin/env bash
# The checks of prereg.md on this machine, from the root of the lab worktree. No time is read. OUT gets the consoles and the raw rows.
set -uo pipefail
OUT=$1; mkdir -p "$OUT"
py() { uv run --offline --no-project --with chess python lab/requal.py "$@"; }
py sig > "$OUT/console-sig.txt" 2>&1; echo "sig exit $?"
py depth > "$OUT/console-depth.txt" 2>&1; echo "depth exit $?"
for k in 0 1; do py ctx $k 2 > "$OUT/console-ctx-$k.txt" 2>&1 & done; wait %1; a=$?; wait %2; echo "ctx exits $a $?"
for k in 0 1 2; do py screen $k 3 > "$OUT/console-screen-$k.txt" 2>&1 & done; for j in $(jobs -p); do wait "$j"; echo "screen exit $?"; done
cp -r lab-out/. "$OUT/"
py analyse "$OUT" > "$OUT/analysis.txt" 2>&1; echo "analyse exit $?"
