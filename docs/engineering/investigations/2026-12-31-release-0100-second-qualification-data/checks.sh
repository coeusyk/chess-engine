#!/bin/bash
# The checks before the matches, one part per call, from the run folder of prepare_run.sh. Needs the freeze and the owner's word.
#   bash checks.sh ci|tactics|threads|endgames          on WSL
#   bash checks.sh tables|clock|bench                   on native Windows, in one session with memory_session.sh
#   bash checks.sh tactics-verdict [BUDGET]       on WSL, after tactics: its verdicts again from the searches on disk, with a larger proof budget or after
#                                                 results/tactics/explained.txt was written. It searches again only what a new list adds
# Every part writes results/PART/verdict.txt and ends with the status of its verdict. Every part but ci and tactics-verdict refuses to run twice.
# tactics keeps the output of every verdict in results/tactics/verdicts/N.
# PY12: Python 3.12 with python-chess 1.11.2. STOCKFISH: the pinned Stockfish 19, for the endgames and as the judge. CORPORA: the folder data/ of a
# checkout. VEX_LOCK: the host lock. VEX_PWSH: Windows PowerShell 7. The native parts use JAVA_HOME_WIN and VEX_PYTHON_WIN as Windows paths.
set -eu -o pipefail
part=$1; run=$(cd "$(dirname "$0")" && pwd); cd "$run"
i=repo/docs/engineering/investigations
rel=$i/2026-12-31-release-0100-second-qualification-data harness=$i/2026-12-18-empyrean-1-qualification-data/step1.py stage1=$i/2026-12-23-h512-s8a-production-qualification-data
net=empyrean-1.nnue out=results/$part
if [ "${2:-}" != inside ]; then
  mode=-s; case $part in threads|tables|clock|bench|tactics-verdict) mode=-x;; esac
  bash verify_run.sh
  case $part in
    ci) mkdir -p "$out";;
    tactics|threads|endgames|tables|clock|bench) mkdir -p results; mkdir "$out" || { echo "$part was run already" >&2; exit 2; };;  # of two starts at once only one goes on
    tactics-verdict) [ -e results/tactics/new.jsonl ] || { echo "tactics has not run" >&2; exit 2; };;
    *) echo "unknown part $part" >&2; exit 2;;
  esac
  exec flock $mode "$VEX_LOCK" bash "$0" "$part" inside "${2:-20000000}"
fi
[ $part != tactics-verdict ] || out=results/tactics
stockfish() { echo "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0  $STOCKFISH" | sha256sum -c --quiet; }
tactics_verdict() {  # BUDGET. 0 only when the screen itself and the searches at 10,000,000 nodes pass, at this budget
  local n=1 bad=0; while [ -e "$out/verdicts/$n" ]; do n=$((n + 1)); done
  local v=$out/verdicts/$n; mkdir -p "$v" || return 1
  stockfish || return 1
  "$PY12" repo/tools/mate_moves.py "$out/old.jsonl" "$out/new.jsonl" --reference-jar old.jar --candidate-jar new.jar --judge "$STOCKFISH" --cache "$out/verdicts.jsonl" \
    --budget "$1" | tee "$v/screen.txt" || bad=1
  stamp "verdict $n: mating moves judged"
  "$PY12" "$rel/release_checks.py" search-again "$out" $net "$1" > "$v/search-again.txt" || return 1
  stamp "verdict $n: searched again at 10,000,000 nodes"
  stockfish || return 1
  "$PY12" "$rel/release_checks.py" short-mates "$out" "$STOCKFISH" "$1" | tee "$v/short-mates.txt" || bad=1
  cat "$v/screen.txt" "$v/short-mates.txt" > "$out/verdict.txt"
  return $bad
}
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/times.txt"; }
native() { "$VEX_PWSH" -NoProfile -Command "\$ErrorActionPreference='Stop'; \$env:JAVA='$JAVA_HOME_WIN\\bin\\java.exe'; \$env:JAVA_HOME='$JAVA_HOME_WIN'; \$env:PATH='$JAVA_HOME_WIN\\bin;'+\$env:PATH; $1; exit \$LASTEXITCODE" < /dev/null; }
bash verify_run.sh
stamp "$part start"
status=0
case $part in
  ci)
    GH_REPO=coeusyk/chess-engine python3 repo/tools/ci_gate.py $(cat commits.txt) | tee "$out/verdict.txt" || status=1;;
  tactics)
    for side in old new; do "$PY12" -I "$harness" tactics $side.jar $net mates.tsv "$out/$side.jsonl"; stamp "$side searched"; done
    tactics_verdict "$3" || status=1;;
  tactics-verdict)
    tactics_verdict "$3" || status=1;;
  threads)
    # The harness plays Classical when the network argument is empty.
    for e in classical network; do
      eval_net=""; [ $e = classical ] || eval_net=$net
      "$PY12" -I "$harness" threads new.jar "$eval_net" threads.fens "$out/$e.jsonl"
      "$PY12" "$rel/release_checks.py" threads "$out/$e.jsonl" | tee -a "$out/verdict.txt" || status=1
    done;;
  endgames)
    c=(--corpus "$CORPORA/quiet-labeled.epd" --corpus "$CORPORA/quiet-labeled-augmented.epd" --corpus "$CORPORA/wdl-selfplay.epd")
    for e in classical network; do
      eval_args=(); [ $e = classical ] || eval_args=(--eval-file "$run/$net")
      for side in old new; do
        "$PY12" repo/tools/endgame_assessment.py --vex $side.jar --stockfish "$STOCKFISH" --cache tablebase-cache.jsonl --minutes 60 --max-requests 600 \
          "${c[@]}" --out "$out/$side-$e" "${eval_args[@]}" > "$out/$side-$e.txt" 2>&1
        stamp "$side $e played"
      done
      "$PY12" "$rel/release_checks.py" endgames "$out/old-$e" "$out/new-$e" | tee "$out/verdict-$e.txt" || status=1
    done
    cat "$out"/verdict-*.txt > "$out/verdict.txt";;
  tables)
    (cd tables && sha256sum -c --quiet "../$i/2026-12-29-local-syzygy-probing-data/stage1/tables.sha256")
    native "& '$VEX_PYTHON_WIN' -I syzygy_check.py new.jar tables syzygy-positions.json results/tables/out $net" | tee "$out/verdict.txt" || status=1;;
  clock)
    for e in classical network; do
      eval_args=""; [ $e = classical ] || eval_args="--eval-type NNUE --eval-file $net"
      native "& '$VEX_PYTHON_WIN' -I no_increment.py new.jar noob_3moves.epd results/clock/$e.jsonl 10000 0 24 200 6 0 $eval_args" | tee "$out/$e.txt"
    done
    "$PY12" "$rel/release_checks.py" clock "$out/classical.jsonl" "$out/network.jsonl" | tee "$out/verdict.txt" || status=1;;
  bench)
    # Reported beside old, never binding. Jar paths in a variant file are relative to the file.
    for e in classical network; do
      a=""; [ $e = classical ] || a=', "appArgs": ["--eval-type", "NNUE", "--eval-file", "empyrean-1.nnue"]'
      printf '[{"name": "old", "jar": "../../old.jar"%s}, {"name": "new", "jar": "../../new.jar"%s}]\n' "$a" "$a" > "$out/$e.json"
      native "& ./tools/native-bench-pairs.ps1 -Variants results/bench/$e.json -OutDir results/bench/$e -Pairs 7 -Depth 13 -MinFreeMiB 4096" > "$out/$e.txt" 2>&1
      python3 repo/tools/bench_gate.py "$out/$e/runs.json" --reference old --candidate new | tee -a "$out/verdict.txt" || true
    done;;
esac
stamp "$part done, status $status"
exit $status
