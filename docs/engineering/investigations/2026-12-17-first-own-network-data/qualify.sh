#!/bin/bash
# From the last checkpoint to a frozen network, without touching the yardstick.
# Usage: qualify.sh CHECKPOINT_DIR WORK_DIR NAME SCORER.jar ENGINE.jar HOLDOUT.bf   (from the repository root, PY = Python with numpy and torch)
# WORK_DIR already holds hold.tsv and hold-classical.all (Classical on the first 200,000 holdout rows) and par.fens (2,000 positions) with its colour flips.
set -eu
q=$1/quantised.bin w=$2 name=$3 scorer=$4 engine=$5 hold=$6
d=docs/engineering/investigations/2026-12-17-first-own-network-data
score=docs/engineering/investigations/2026-12-17-playing-strength-direction-data/score.py
test ! -e "$w/frozen.json"
parity() {
  for x in par par-flip; do $PY -I $score "$scorer" "$1" eval "$w/$x.fens" "$w/$x-$2" 0/1; $PY -I $d/parity.py "$q" "$w/$x.fens" "$w/$x-$2.0" "$2" | tee -a "$w/parity.txt"; done
  ! grep -v 'exact 2000 max abs diff 0' "$w/parity.txt"
  cmp "$w/par-$2.0" "$w/par-flip-$2.0"
}
$PY -I $d/convert.py "$q" "$w/$name-400.nnue" "$name" 400
parity "$w/$name-400.nnue" 400
$PY $d/calibrate.py "$hold" "$w/hold.tsv" "$w/hold-classical.all" "$q" | tee "$w/calibration.txt"
scale=$(grep -o 'scale [0-9]*' "$w/calibration.txt" | cut -d' ' -f2)
$PY -I $d/convert.py "$q" "$w/$name.nnue" "$name" "$scale"
parity "$w/$name.nnue" "$scale"
$d/accumulators.sh "$engine" "$w/$name.nnue" "$w/par.fens" 100 | tee "$w/accumulators.txt"
printf '{"network": "%s", "output_scale": %s, "quantised_sha256": "%s", "nnue_sha256": "%s", "frozen_at": "%s"}\n' "$name" "$scale" "$(sha256sum < "$q" | cut -c1-64)" "$(sha256sum < "$w/$name.nnue" | cut -c1-64)" "$(date -u +%FT%TZ)" | tee "$w/frozen.json"
chmod a-w "$w/frozen.json" "$w/$name.nnue"
