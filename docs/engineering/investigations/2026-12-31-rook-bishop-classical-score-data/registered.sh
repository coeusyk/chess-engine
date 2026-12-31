#!/bin/bash
# registered.sh LABEL JAR [NETWORK FILE] : the 20 registered endgames with the registered tool and limits, as a diagnostic. Written to rc/endgames/LABEL.
cd "$(dirname "$0")"; . ../release-0100/env.sh; R=../../chess-engine; mkdir -p rc/endgames
[ -e rc/endgames/cache.jsonl ] || cp tt/screen/cache.jsonl rc/endgames/cache.jsonl
$PY12 $R/tools/endgame_assessment.py --vex $(readlink -f jars/$2.jar) --stockfish $STOCKFISH --cache rc/endgames/cache.jsonl --minutes 60 --max-requests 900 \
  --corpus $R/data/quiet-labeled.epd --corpus $R/data/quiet-labeled-augmented.epd --corpus $R/data/wdl-selfplay.epd --out rc/endgames/$1 ${3:+--eval-file $(readlink -f $3)} > rc/endgames/$1.txt 2>&1
r=$?; [ $r = 0 ] && [ "$(wc -l < rc/endgames/$1/results.jsonl)" = 20 ] || exit 1
