#!/usr/bin/env bash
# Rebuild the whole census from the committed PGNs with the 5-man tables present at the time of the run.
set -e
cd @WORK@/work/d
H=@SHARED@/bin/heavy
PY=@SHARED@/venv/bin/python
[ -n "$SKIP_PASS1" ] || { rm -rf pass1; mkdir -p pass1; for s in $(seq 0 11); do $H $PY -I pass1.py $s 12 pass1/s$s.jsonl > pass1/s$s.log 2>&1 & done; wait; }
[ -n "$SKIP_PASS1" ] || $PY -I dedup.py > dedup.txt
rm -rf pass2; ./run_pass2.sh pass2
rm -rf out; $H $PY -I aggregate.py pass2 out > aggregate.txt
$H $PY -I verify_errors.py out pass2/tbsel > verify_errors.txt
$H $PY -I check_tables.py pass2/tbsel check_tables.txt
$PY -I qcheck.py > qcheck.txt
$PY -I wrong_resign.py > wrong_resign.txt
