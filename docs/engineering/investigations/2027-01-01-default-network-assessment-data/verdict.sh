#!/bin/bash
# The verdict of an ended match, from the run folder. It searches positions of the PGN and plays nothing.
#   bash verdict.sh sprt | sprt-2        the match of the networks: who played, wrong adjudications, then the verdict
#   bash verdict.sh BLOCK | BLOCK-2      is an external block valid? No score is shown
#   bash verdict.sh external with|without        the campaign, after every block is valid
#   bash verdict.sh NAME preflight       before the match: can the check of who played tell its sides apart? It starts the engines for a handshake and needs no game
# PY12, STOCKFISH, VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN and JAVA_HOME_WIN as in stage1.sh and native_session.sh. Exit 0: a verdict. 3: HELD or VOID.
set -eu -o pipefail
run=$(cd "$(dirname "$0")" && pwd); cd "$run"
name=$1 i=repo/docs/engineering/investigations; here=$i/2027-01-01-default-network-assessment-data
if [ "$name" = external ]; then
  python3 "$here/matches.py" external . "$2" > external-report.txt || { cat external-report.txt; exit 3; }
  mv external-report.txt external-verdict.json; cat external-verdict.json; python3 "$here/decide.py" .; exit 0
fi
ops=$name-ops
H=31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585 E=490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748
case $name in
  sprt*) pins="--network-sha256 NEW=$H --network-sha256 OLD=$E" limit=800;;
  rehearsal-match|rehearsal-stop) pins="--network-sha256 NEW=$E" limit=100;;  # OLD is Classical
  rehearsal-block) pins="--network-sha256 $E" limit=100;;
  *h512*) pins="--network-sha256 $H" limit=100;;
  *empyrean*) pins="--network-sha256 $E" limit=100;;
  *) pins="" limit=100;;
esac
who_played() {  # the identity check of this match, with more arguments
  "$VEX_PWSH" -NoProfile -Command "\$env:PATH='$JAVA_HOME_WIN\\bin;'+\$env:PATH; & '$VEX_PYTHON_WIN' repo/tools/evaluator_check.py --manifest $name/arguments.json --pgn $name/match.pgn $pins --limit $limit $*; exit \$LASTEXITCODE" < /dev/null
}
# prepare_matches.sh asks this for every match. A match whose players this check could not tell apart would be HELD after its last game.
if [ "${2:-}" = preflight ]; then who_played --preflight-only; exit; fi
# A run that was killed with its machine leaves no exit.txt. Its cause has to be written down before it is judged, and the lock shows that nothing of it runs any more.
[ -e "$ops/exit.txt" ] || [ -s "$ops/cause.txt" ] || { echo "$name has not ended. If nothing of it runs any more it was killed: write $ops/cause.txt and run this again" >&2; exit 2; }
[ "${2:-}" = inside ] || exec flock -s -w 3600 "$VEX_LOCK" bash "$0" "$name" inside
[ -e "$ops/exit.txt" ] || echo killed > "$ops/exit.txt"
# A verdict is made once. The checks are not run again until one of them passes: a HELD run stays HELD, or becomes VOID when its cause allows a repetition.
if [ -s "$ops/verdict.txt" ]; then
  if grep -q '^HELD' "$ops/verdict.txt" && python3 "$here/matches.py" replay "$ops"; then
    mv "$ops/verdict.txt" "$ops/verdict-held.txt"; echo "VOID: the run was HELD and its cause allows a repetition. $(head -1 "$ops/verdict-held.txt")" > "$ops/verdict.txt"
  fi
  cat "$ops/verdict.txt"; [ -e REHEARSAL ] || python3 "$here/decide.py" .
  grep -qE '^(HELD|VOID)' "$ops/verdict.txt" && exit 3; exit 0
fi
case $(cat "$ops/exit.txt") in 2|4|5|6|97) [ -e "$name/match.log" ] || { echo "$name was refused before its start. There is nothing to judge" >&2; exit 2; };; esac
if [ -e "$name/match.pgn" ]; then
  # A verdict is made once, so a wrong setting of this shell must not make it. Nothing is written before these answer. The path of the tables is relative, because the
  # Windows Stockfish finds nothing under a Linux path and says so only in this line.
  printf 'setoption name SyzygyPath value adjudication-tables\nisready\nquit\n' | "$STOCKFISH" | grep -q 'Found 145 WDL and 145 DTZ' \
    || { echo "NO VERDICT: Stockfish does not find the tables of 3 to 5 men in adjudication-tables. Nothing was judged" >&2; exit 2; }
  echo "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0  $STOCKFISH" | sha256sum -c --quiet && "$PY12" -c "import chess" && "$VEX_PWSH" -NoProfile -Command \
    "\$ErrorActionPreference='Stop'; & '$VEX_PYTHON_WIN' --version; & '$JAVA_HOME_WIN\\bin\\java.exe' -version; exit \$LASTEXITCODE" < /dev/null > "$ops/tools.txt" 2>&1 \
    || { echo "NO VERDICT: STOCKFISH, PY12, VEX_PWSH, VEX_PYTHON_WIN or JAVA_HOME_WIN is not set right. Nothing was judged" >&2; exit 2; }
  who_played > "$ops/evaluator.txt" 2>&1 || true
  case $name in sprt*|rehearsal-match|rehearsal-stop)
    "$PY12" "$i/2026-12-21-empyrean-candidate-qualification-data/adjudication_check.py" --pgn "$name/match.pgn" --stockfish "$STOCKFISH" --syzygy adjudication-tables --alpha 0.05 \
      --out "$ops/adjudication.json" > "$ops/adjudication-console.txt" 2>&1 || true;;
  esac
fi
code=0
case $name in
  sprt*|rehearsal-match|rehearsal-stop) python3 "$here/matches.py" sprt . "$name" > "$ops/verdict.txt" || code=$?;;
  *) python3 "$here/matches.py" block . "$name" > "$ops/verdict.txt" || code=$?;;
esac
[ -s "$ops/verdict.txt" ] || { echo "HELD: the verdict could not be made, see the error above" | tee "$ops/verdict.txt"; exit 3; }
cat "$ops/verdict.txt"
[ -e REHEARSAL ] || python3 "$here/decide.py" .
exit $code
