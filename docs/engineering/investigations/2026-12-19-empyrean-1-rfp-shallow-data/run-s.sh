#!/bin/bash
# Revision 5, slice S: the runs of the shallow reverse futility experiment, in order, under the job's host lock.
# Run from this folder. The positions are mates-new-clean.tsv (entries 3,001 to 4,500 of pick9.py's ordering, less
# the one shared with the parity positions).
set -u
T=..
A=$T/wt-evidence/docs/engineering/investigations/2026-12-19-empyrean-1-razoring-ablation-data/ablation.py
NET=$T/step1/empyrean-1.nnue
L=$T/locks/host.lock
stamp() { echo "== $(date -u +%H:%M:%S) $*"; }
python -I - <<'EOF'
import json
with open("rows-new.jsonl", "w") as f:
    for k, line in enumerate(open("mates-new-clean.tsv")):
        fen, white_mate, row = line.rstrip("\n").split("\t")
        f.write(json.dumps({"id": f"new-{k}-row{row}", "fen": fen, "mate": abs(int(white_mate)), "bm": None}) + "\n")
EOF
cp $T/inv-razor/registered-classical.jsonl $T/inv-razor/rows-registered.jsonl .
for arm in C:$T/step5/mem/base-0a1abb9d.jar S2:$T/step5/s2.jar A:$T/step5/candA-40da8fd2.jar K63:$T/step5/k63.jar; do
  stamp "new $arm"
  flock $L python -I $A run nnue ${arm#*:} $NET rows-new.jsonl new-${arm%%:*}.jsonl 6
done
stamp "registered S2"
flock $L python -I $A run nnue $T/step5/s2.jar $NET rows-registered.jsonl reg-S2.jsonl 6
stamp "research registered S2"
flock $L python -I $A research nnue $T/step5/s2.jar $NET registered-classical.jsonl reg-S2.jsonl reg-S2-research.jsonl 6
stamp done
