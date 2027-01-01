#!/usr/bin/env bash
# usage: run.sh classical|empyrean NAME [convert.py options]
W=@WORK@/work/a-impl
TB=@SHARED@/tb/men34
POS=@WORK@/wt/a/docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities-data/four-men/positions.tsv
eval=$1; name=$2; shift 2
exec @SHARED@/venv/bin/python -I $W/convert/convert.py $TB $W/bench/new.jar \
  $W/convert/$eval-$name.jsonl --eval $eval --positions $POS "$@"
