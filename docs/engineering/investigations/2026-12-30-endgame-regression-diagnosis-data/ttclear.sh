#!/bin/bash
# Skeptic check: table emptied before every search, for v0.9.0 (never measured) and on the seed 2 starts (never replicated). One job at a time.
# Run from the lab folder.
source ../release-0100/env.sh
for job in "old 1" "new 2" "old 2"; do
    set -- $job
    TTCLEAR=1 ./run.sh $PY12 diag-kbbk/dlab.py many kbbk $1 --n 40 --seed $2 --least 20 --out diag-skeptic/ttclear-$1-s$2.jsonl
done
echo done
