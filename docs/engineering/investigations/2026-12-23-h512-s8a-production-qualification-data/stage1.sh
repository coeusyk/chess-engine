#!/bin/bash
# Stage 1 of the plan, one part per call, from the root of the checkout that holds this file:
#   stage1.sh tactics|threads|endgames RUN_DIR
# RUN_DIR holds engine-under-test.jar, h512_s8_a.nnue and the files of prepare.py. PY12 is Python 3.12.8 with python-chess 1.11.2, the
# interpreter of the registered harness. The endgame part also needs STOCKFISH (the pinned Stockfish 19) and CORPORA, a folder with the three
# position files its leak check reads. "threads" uses four cores and runs under an exclusive reservation, the other two under a shared one.
set -eu
part=$1 run=$2
here=$(dirname "$0")
harness=$here/../2026-12-18-empyrean-1-qualification-data/step1.py
(cd "$run" && sha256sum -c --quiet "$OLDPWD/$here/identities.SHA256SUMS")
jar=$run/engine-under-test.jar net=$run/h512_s8_a.nnue out=$run/stage1
mkdir -p "$out"
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/stage1.txt"; }
case $part in
  tactics)
    [ ! -e "$out/tactics.jsonl" ] || { echo "already run" >&2; exit 2; }
    stamp "tactics start"
    "$PY12" -I "$harness" tactics "$jar" "$net" "$run/mates.tsv" "$out/tactics.jsonl"
    stamp "tactics searched, repeats start"
    "$PY12" -I "$harness" research "$jar" "$net" "$out/tactics.jsonl" "$out/research.jsonl"
    stamp "repeats done";;
  threads)
    [ ! -e "$out/threads.jsonl" ] || { echo "already run" >&2; exit 2; }
    stamp "four threads start"
    "$PY12" -I "$harness" threads "$jar" "$net" "$run/threads.fens" "$out/threads.jsonl"
    stamp "four threads done";;
  endgames)
    c=(--corpus "$CORPORA/quiet-labeled.epd" --corpus "$CORPORA/quiet-labeled-augmented.epd" --corpus "$CORPORA/wdl-selfplay.epd")
    common=(--vex "$jar" --stockfish "$STOCKFISH" --cache "$run/tablebase-cache.jsonl" --minutes 60 --max-requests 600)
    stamp "endgames, Classical"
    "$PY12" tools/endgame_assessment.py "${common[@]}" "${c[@]}" --out "$out/endgames-classical" > "$out/endgames-classical.txt" 2>&1
    stamp "endgames, network"
    "$PY12" tools/endgame_assessment.py "${common[@]}" "${c[@]}" --out "$out/endgames-network" --eval-file "$net" > "$out/endgames-network.txt" 2>&1
    stamp "endgames done";;
  *) echo "unknown part $part" >&2; exit 2;;
esac
