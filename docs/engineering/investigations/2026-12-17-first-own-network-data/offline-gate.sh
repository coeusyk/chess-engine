#!/bin/bash
# The offline gate, the same for every evaluator. Usage: offline-gate.sh SCORER.jar EVALUATOR(classical | network.nnue) OUT_DIR   (run from the repository root)
# Scores Classical and the evaluator on all 41,045 yardstick positions, without a search and after 10,000 nodes, then compares them with gate.py.
# OUT_DIR must be new, so no score from an earlier run can enter. Set PY to a Python with numpy.
set -eu
jar=$1 ev=$2 out=$3 PY=${PY:-python3}
data=docs/engineering/investigations
labels=$data/2026-12-08-reference-label-audit-data/labels.tsv
echo "a4755eb0fa78a302ce63296e993adeee97c9bc34241c7b598d1bc639d59d4f42  $labels" | sha256sum -c --quiet
echo "dfe52fab20b32d6cdef2068c7925a401ad6198b6cfaa9bf27483e3965d1bc5e9  $jar" | sha256sum -c --quiet
mkdir "$out"
tail -n +2 $labels | cut -f1 > "$out/fens.txt"
for mode in eval 10000; do
  for side in classical candidate; do
    e=classical; [ $side = candidate ] && e=$ev
    pids=()
    for k in $(seq 0 11); do $PY -I $data/2026-12-17-playing-strength-direction-data/score.py "$jar" "$e" $mode "$out/fens.txt" "$out/$mode-$side" $k/12 & pids+=($!); done
    for p in "${pids[@]}"; do wait $p; done
  done
done
for mode in eval 10000; do echo -n "$mode  "; $PY $data/2026-12-17-first-own-network-data/gate.py $labels $data/2026-12-17-first-own-network-data/yardstick-games.txt "$out/$mode-classical" "$out/$mode-candidate" 12; done | tee "$out/result.txt"
