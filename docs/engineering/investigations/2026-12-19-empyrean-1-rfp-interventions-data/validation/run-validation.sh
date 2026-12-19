#!/bin/bash
# Validation of the clearance correction, in the order of validation/PREREGISTRATION.txt. Run from this folder.
set -u
T=..
A=$T/wt-evidence/docs/engineering/investigations/2026-12-19-empyrean-1-razoring-ablation-data/ablation.py
NET=$T/step1/empyrean-1.nnue
MATES=$T/step1/mates.tsv
C=$T/step5/mem/base-0a1abb9d.jar
K=$T/step5/k63.jar
stamp() { echo "== $(date -u +%H:%M:%S) $*"; }
cp $T/inv-razor/registered-classical.jsonl $T/inv-razor/rows-registered.jsonl .
python -I $A rows-disjoint $MATES 1500 1500 rows-heldout.jsonl
stamp heldout C
python -I $A run nnue $C $NET rows-heldout.jsonl held-C.jsonl 6
stamp heldout K63
python -I $A run nnue $K $NET rows-heldout.jsonl held-K63.jsonl 6
stamp registered K63
python -I $A run nnue $K $NET rows-registered.jsonl reg-K63.jsonl 6
stamp research registered K63
python -I $A research nnue $K $NET registered-classical.jsonl reg-K63.jsonl reg-K63-research.jsonl 6
stamp done
