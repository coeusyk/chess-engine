#!/bin/bash
# The slice T runs in the order they ran, six engine processes at a time.
# Usage: run-all.sh PYTHON JAR NETWORK MATES_TSV
# Run from an empty folder that holds registered-classical.jsonl and registered-nnue.jsonl, the two evaluators'
# records split out of tactics-develop.jsonl in step1-results.zip of the qualification data.
set -u
PY=$1 JAR=$2 NET=$3 MATES=$4
A=$(dirname "$0")/ablation.py
stamp() { echo "== $(date -u +%H:%M:%S) $*"; }
$PY -I $A rows-registered $MATES rows-registered.jsonl
$PY -I $A rows-disjoint $MATES 1000 500 rows-disjoint.jsonl
stamp registered nnue-norazor
$PY -I $A run nnue-norazor $JAR $NET rows-registered.jsonl reg-norazor.jsonl 6
stamp research registered nnue-norazor
$PY -I $A research nnue-norazor $JAR $NET registered-classical.jsonl reg-norazor.jsonl reg-norazor-research.jsonl 6
stamp disjoint classical
$PY -I $A run classical $JAR $NET rows-disjoint.jsonl dis-classical.jsonl 6
stamp disjoint nnue
$PY -I $A run nnue $JAR $NET rows-disjoint.jsonl dis-nnue.jsonl 6
stamp disjoint nnue-norazor
$PY -I $A run nnue-norazor $JAR $NET rows-disjoint.jsonl dis-norazor.jsonl 6
stamp research disjoint nnue
$PY -I $A research nnue $JAR $NET dis-classical.jsonl dis-nnue.jsonl dis-nnue-research.jsonl 6
stamp research disjoint nnue-norazor
$PY -I $A research nnue-norazor $JAR $NET dis-classical.jsonl dis-norazor.jsonl dis-norazor-research.jsonl 6
stamp done
