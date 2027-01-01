#!/bin/bash
# Stage 1, the screening, one part per call, on WSL from the run folder of prepare_run.sh. Every part needs the owner's word. This file is not that word.
#   bash stage1.sh registered     h512_s8_a on the registered suite of 1,070 positions, with the rules of 2026-12-23. The rows of Classical are the saved ones
#   bash stage1.sh threads        h512_s8_a with four threads
#   bash stage1.sh endgames       h512_s8_a in the played endgames. The result of Classical is the saved one
#   bash stage1.sh fresh          Classical, Empyrean I and h512_s8_a on the 1,500 fresh mates. Goes on where it stopped
# A part that has its verdict is never run again. "fresh" goes on after an interruption, because it records every failure of an engine as it happens. The other parts do not
# always, so after an interruption they start anew only when its cause is written down in stage1/restart-PART/cause.txt or owner.txt (matches.py says how). With
# the cause "network" the part is not repeated: the assessment of h512_s8_a has ended, and decide.py goes on without its missing parts. The unfinished
# files are kept in stage1/unfinished-TIME. With four threads a fault in them counts and is not run away from. One cause needs no note: the endgames ask an online
# tablebase, and when nothing but its answers or the time is missing, they give no verdict, keep the answers in the cache, and may be started again.
# A correctness rule that stays unresolved ("registered" and "fresh") blocks every game until there is evidence or the owner decides in stage1/owner.txt (decide.py says how).
# The saved results are those of the same jar, harness, positions and options (qualification of v0.10.0, 2026-12-31). prepare_run.sh put them into stage1/saved.
# PY12: Python 3.12 with python-chess 1.11.2. STOCKFISH: the pinned Stockfish 19. CORPORA: the folder data/ of a checkout. VEX_LOCK: the host lock.
set -eu -o pipefail
part=${1:-}; run=$(cd "$(dirname "$0")" && pwd); cd "$run"
i=repo/docs/engineering/investigations
here=$i/2027-01-01-default-network-assessment-data harness=$i/2026-12-18-empyrean-1-qualification-data/step1.py rules=$i/2026-12-23-h512-s8a-production-qualification-data
net=h512_s8_a.nnue out=stage1
case $part in registered|threads|endgames|fresh) ;; *) echo "unknown part: $part" >&2; exit 2;; esac
[ ! -e REHEARSAL ] || { echo "REFUSED: stage 1 is not part of the rehearsal" >&2; exit 2; }
if [ "${2:-}" != inside ]; then
  exec flock -x -w 3600 "$VEX_LOCK" bash "$0" "$part" inside  # alone, because the registered harness also has a limit of time for each position
fi
bash verify_run.sh
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/times.txt"; }
begin() {  # VERDICT FILE...
  [ ! -s "$out/$1" ] || { echo "already run: $1" >&2; exit 2; }
  local aside=$out/unfinished-$(date -u +%Y%m%dT%H%M%SZ) f left="" code=0; shift
  for f; do [ ! -e "$out/$f" ] || left="$left $f"; done
  [ -n "$left" ] || return 0
  if [ $part = endgames ] && [ -s $out/endgames-h512/results.jsonl ]; then
    python3 "$here/outage.py" $out/endgames-h512/results.jsonl $out/endgames-correctness.json > /dev/null || code=$?
    if grep -q 'illegal move by Vex' $out/endgames-h512/results.jsonl; then  # it stays on record, whatever else went wrong. A line that was cut off stops outage.py, not this
      mkdir -p $out/restart-endgames; echo "network: an illegal move of Vex with h512_s8_a is on record in endgames-h512/results.jsonl" > $out/restart-endgames/cause.txt
      echo "The assessment of h512_s8_a ends: an illegal move is on record" >&2; python3 "$here/decide.py" .; exit 1
    fi
    [ -s $out/endgames-h512/summary.json ] || code=0  # it was also interrupted, and that needs its own cause
  fi
  { [ $code = 3 ] && [ ! -e $out/restart-$part ]; } || python3 "$here/matches.py" replay $out/restart-$part || { echo "HELD: $part was interrupted. Write the cause to $out/restart-$part/cause.txt first" >&2; exit 3; }
  mkdir "$aside"; for f in $left; do mv "$out/$f" "$aside/"; done
  [ ! -e $out/restart-$part ] || mv $out/restart-$part "$aside/"  # the next interruption needs its own cause
}
echo "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0  $STOCKFISH" | sha256sum -c --quiet
stamp "$part start"
case $part in
  registered)
    begin registered.json tactics.jsonl research.jsonl severity.json reports.json
    cp $out/saved/tactics-classical.jsonl $out/tactics.jsonl
    "$PY12" -I "$harness" tactics new.jar "$net" mates.tsv $out/tactics.jsonl
    "$PY12" -I "$harness" research new.jar "$net" $out/tactics.jsonl $out/research.jsonl
    "$PY12" "$rules/analyze_stage1.py" severity $out/tactics.jsonl $out/research.jsonl "$rules/reachability.tsv" "$STOCKFISH" $out/severity.json > /dev/null
    "$PY12" "$rules/analyze_stage1.py" tactics $out/tactics.jsonl $out/research.jsonl "$rules/reachability.tsv" $out/severity.json > $out/registered.part
    # The registered rules accept a mate line that stops early. Here the prover has to confirm every mate report of the network as well.
    "$PY12" -I "$here/screening.py" reports new.jar $out/reports.json $out/tactics.jsonl $out/research.jsonl
    mv $out/registered.part $out/registered.json; cat $out/registered.json;;
  threads)
    "$PY12" "$rules/analyze_stage1.py" threads $out/saved/threads-empyrean-1.jsonl > $out/threads-empyrean-1.json
    if grep -qE '"error"|"legal": false|"desync": [1-9]' $out/threads.jsonl 2>/dev/null; then echo "the unfinished run has a fault, which counts"
    else begin threads-h512_s8_a.json threads.jsonl; fi
    [ -e $out/threads.jsonl ] || "$PY12" -I "$harness" threads new.jar "$net" threads.fens $out/threads.jsonl
    "$PY12" "$rules/analyze_stage1.py" threads $out/threads.jsonl > $out/threads.part; mv $out/threads.part $out/threads-h512_s8_a.json; cat $out/threads-h512_s8_a.json;;
  endgames)
    "$PY12" "$rules/analyze_stage1.py" endgames $out/saved/endgames-classical.json $out/saved/endgames-empyrean-1.json > $out/endgames-empyrean-1.json
    begin endgames-h512_s8_a.json endgames-h512 endgames-h512.txt endgames-correctness.json
    "$PY12" repo/tools/endgame_assessment.py --vex new.jar --stockfish "$STOCKFISH" --cache tablebase-cache.jsonl --minutes 60 --max-requests 600 \
      --corpus "$CORPORA/quiet-labeled.epd" --corpus "$CORPORA/quiet-labeled-augmented.epd" --corpus "$CORPORA/wdl-selfplay.epd" \
      --out $out/endgames-h512 --eval-file "$run/$net" > $out/endgames-h512.txt 2>&1
    python3 "$here/outage.py" $out/endgames-h512/results.jsonl $out/endgames-correctness.json || case $? in
      3) echo "NO VERDICT: the tablebase or the time ran out. Start this part again"; exit 3;;
      *) echo "HELD: an engine failed as well. A new start needs the cause in $out/restart-endgames/cause.txt"; exit 3;; esac
    "$PY12" "$rules/analyze_stage1.py" endgames $out/saved/endgames-classical.json $out/endgames-h512/summary.json > $out/endgames.part
    mv $out/endgames.part $out/endgames-h512_s8_a.json; cat $out/endgames-h512_s8_a.json;;
  fresh)
    [ ! -s $out/fresh/verdict.json ] || { echo "already run: fresh" >&2; exit 2; }
    "$PY12" -I "$here/screening.py" search new.jar "$net" fresh-mates.tsv $out/fresh
    "$PY12" -I "$here/screening.py" judge new.jar "$STOCKFISH" $out/fresh;;
esac
stamp "$part done"
python3 "$here/decide.py" .
