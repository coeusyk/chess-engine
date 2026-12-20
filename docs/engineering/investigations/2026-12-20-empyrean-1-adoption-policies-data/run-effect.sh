#!/bin/bash
# Revision 6, slice E6: the effect of the tactical policy's part 2, run after the policy text was committed (60afa4f8).
# Each side is searched with the jar its existing 1,000,000-node records came from: Classical with develop's jar
# (bfc08c9b, the registered Classical records), candidate C with candC-ee0b7d7b.jar on the registered set and with
# base-0a1abb9d.jar on the 1,499 new positions (slice S's records). Those C builds search identically to V8.
# Everything runs under the job's host lock. Run from this folder.
# Committed copy: the Stockfish path is redacted to TOOLS/, the tools folder of the native host; the pin check below
# names the executable that ran. Otherwise the script is the one that ran. Its first attempt ran under an outer flock
# on the same lock and was stopped while waiting, before any search; the recorded run is the second (run-effect.log).
set -u
T=..
export ABLATION_PY=$T/wt-evidence/docs/engineering/investigations/2026-12-19-empyrean-1-razoring-ablation-data/ablation.py
NET=$T/step1/empyrean-1.nnue
CL=$T/step1/develop.jar
CREG=$T/step5/candC-ee0b7d7b.jar
CNEW=$T/step5/mem/base-0a1abb9d.jar
SF=TOOLS/external-engines/stockfish-19/stockfish/stockfish-windows-x86-64-universal.exe
L=$T/locks/host.lock
stamp() { echo "== $(date -u +%H:%M:%S) $*"; }
echo "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0  $SF" | sha256sum -c --quiet || { echo "Stockfish 19 pin differs"; exit 3; }
echo "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748  $NET" | sha256sum -c --quiet || { echo "network differs"; exit 3; }
unzip -o -q $T/wt-evidence/docs/engineering/investigations/2026-12-19-empyrean-1-rfp-shallow-data/records.zip rows-new.jsonl new-C.jsonl
cp $T/inv-razor/registered-classical.jsonl $T/step5/tact-C/reg-C.jsonl $T/step5/tact-C/reg-C-research.jsonl .
stamp "Classical at 1,000,000 nodes on the new positions"
flock $L python -I $ABLATION_PY run classical $CL - rows-new.jsonl new-Classical.jsonl 6
stamp "re-search of every short miss, registered set"
flock $L python -I policy_effect.py research-all classical $CL - registered-classical.jsonl - reg-Classical-research.jsonl 6
flock $L python -I policy_effect.py research-all nnue $CREG $NET reg-C.jsonl reg-C-research.jsonl reg-C-research-more.jsonl 6
stamp "re-search of every short miss, new set"
flock $L python -I policy_effect.py research-all classical $CL - new-Classical.jsonl - new-Classical-research.jsonl 6
flock $L python -I policy_effect.py research-all nnue $CNEW $NET new-C.jsonl - new-C-research.jsonl 6
stamp "effect"
CLASSES=$T/wt-evidence/docs/engineering/investigations/2026-12-19-empyrean-1-tactical-policy-data/classes.tsv
flock $L python -I policy_effect.py effect registered registered-classical.jsonl reg-C.jsonl reg-Classical-research.jsonl \
  reg-C-research.jsonl,reg-C-research-more.jsonl $CLASSES $SF effect-registered.json > effect-registered.out
flock $L python -I policy_effect.py effect new new-Classical.jsonl new-C.jsonl new-Classical-research.jsonl \
  new-C-research.jsonl - $SF effect-new.json > effect-new.out
stamp done
