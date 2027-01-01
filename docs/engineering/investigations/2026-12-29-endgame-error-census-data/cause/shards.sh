#!/usr/bin/env bash
# shards.sh TASKS.jsonl OUTDIR NSHARDS PARALLEL
D=@WORK@/work/d/classify
H=@SHARED@/bin/heavy
PY=@SHARED@/venv/bin/python
mkdir -p "$2"
seq 0 $(($3-1)) | xargs -P "$4" -I{} "$H" "$PY" -I "$D/run_search.py" "$1" {} "$3" "$2/s{}.jsonl"
