#!/bin/bash
# The registered stage 1 for h512_s8_a, as a diagnostic on the build of #640. The harnesses, positions and limits are the registered ones. Different
# from the registered run: the jar, the output folder, a copy of the tablebase cache, and two processors for the check with four threads.
cd "$(dirname "$0")"; . ../release-0100/env.sh
R=../../chess-engine; D=$R/docs/engineering/investigations; Q=../h512-heads/qualification; O=tt/screen; N=$(readlink -f $Q/h512_s8_a.nnue); J=$(readlink -f jars/fix.jar)
H=$D/2026-12-18-empyrean-1-qualification-data/step1.py; mkdir -p $O; stamp() { echo "$(date -u +%FT%TZ) $1" >> $O/stage1.txt; }
sha256sum $J $N $H $R/tools/endgame_assessment.py $Q/mates.tsv $Q/threads.fens $Q/reachability-2.tsv | sed 's# /.*/# #' > $O/identities.txt
case $1 in
tactics) stamp "tactics start"; $PY12 -I $H tactics $J $N $Q/mates.tsv $O/tactics.jsonl; $PY12 -I $H research $J $N $O/tactics.jsonl $O/research.jsonl; stamp "tactics done";;
threads) stamp "threads start"; $PY12 -I $H threads $J $N $Q/threads.fens $O/threads.jsonl; stamp "threads done";;
endgames) [ -e $O/cache.jsonl ] || cp $Q/tablebase-cache.jsonl $O/cache.jsonl; C="--corpus $R/data/quiet-labeled.epd --corpus $R/data/quiet-labeled-augmented.epd --corpus $R/data/wdl-selfplay.epd"
  K="--vex $J --stockfish $STOCKFISH --cache $O/cache.jsonl --minutes 60 --max-requests 600"
  stamp "endgames Classical"; $PY12 $R/tools/endgame_assessment.py $K $C --out $O/endgames-classical > $O/endgames-classical.txt 2>&1
  stamp "endgames network"; $PY12 $R/tools/endgame_assessment.py $K $C --out $O/endgames-network --eval-file $N > $O/endgames-network.txt 2>&1; stamp "endgames done";;
esac
