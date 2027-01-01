#!/usr/bin/env bash
# Plays one registered match or external block under one exclusive reservation, with the quiet-host check, the pressure monitor and a limit of time.
# Every start needs the owner's explicit word. This file is not that word.
#   bash run_match.sh sprt | sprt-2 | BLOCK | BLOCK-2        from the run folder of prepare_run.sh. BLOCK is a name from matches.py blocks
# "-2" is the one repetition of a run that was VOID. It is refused unless the verdict of the first run says VOID. For a HELD run write NAME-ops/cause.txt (matches.py says
# how) and run verdict.sh again: a demonstrated cause outside the engines makes it VOID. With an unknown cause it stays HELD until the owner has decided.
# A start that was refused (exit 2, 4, 5, 6, 97) has played nothing and may be tried again. A start that failed in any other way is HELD like a match.
# REHEARSAL, a file of prepare_run.sh, makes the folder one for the rehearsal: only rehearsal-* runs there, and it runs nowhere else.
# The frame is run_match.sh of 2026-12-31. The console, which shows the running score, goes to NAME-ops/console.txt and is not read before the verdict.
#   VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN, JAVA, CUTECHESS and VEX_EXTERNAL_ENGINES set (the last four as Windows paths)
#   JAVA is the folder of the JDK, as sprt.ps1 reads it, and not java.exe
# The match of the networks starts only when decide.py says "RUN stage 3", a block only when it says "RUN stage 4", and one of h512_s8_a only "with h512_s8_a".
# Exit 2: unknown name. 3: played already, active, not the next step, or no void run to repeat. 4: the host is not quiet. 5: the checks on GitHub have not all passed.
# 6: the run folder is not the prepared one. 97: the host gate failed. In all of these nothing has started. 7: the folder was changed during the match.
set -u
run=$(cd "$(dirname "$0")" && pwd); cd "$run"
name=${1:-}; m=$run/$name ops=$run/$name-ops
here=repo/docs/engineering/investigations/2027-01-01-default-network-assessment-data quiet=$run/repo/docs/engineering/investigations/2026-12-22-h512-output-heads-data/quiet_host.py
case $name in rehearsal-*) rehearsal=1;; *) rehearsal=0;; esac
[ "$rehearsal" = "$([ -e REHEARSAL ] && echo 1 || echo 0)" ] || { echo "REFUSED: a rehearsal and a registered match never share a folder"; exit 2; }
case $name in
  rehearsal-match|rehearsal-block) launcher=launch_rehearsal.ps1 limit=900;;
  rehearsal-stop) launcher=launch_rehearsal.ps1 limit=60;;
  sprt|sprt-2) launcher=launch_sprt.ps1 limit=23400;;
  *) python3 "$here/matches.py" blocks with | cut -d' ' -f1 | grep -qxF -- "${name%-2}" || { echo "unknown name: $name" >&2; exit 2; }
     launcher=launch_external.ps1 limit=2700;;
esac
if [ "${2:-}" != inside ]; then
  if [ "$rehearsal" = 0 ]; then
    step=$(python3 "$here/decide.py" .)
    case $name:${step%%$'\n'*} in
      sprt:RUN\ stage\ 3|sprt-2:RUN\ stage\ 3|*_v0.10.0-*:RUN\ stage\ 4\ with\ h512_s8_a) ;;
      *h512*:*) echo "REFUSED: the results so far do not lead to $name. $step"; exit 3;;
      *_v0.10.0-*:RUN\ stage\ 4\ without\ h512_s8_a) ;;
      *) echo "REFUSED: the results so far do not lead to $name. $step"; exit 3;;
    esac
  fi
  case $name in *-2) grep -q '^VOID' "$run/${name%-2}-ops/verdict.txt" 2>/dev/null || { echo "REFUSED: ${name%-2} was not void"; exit 3; };; esac
  if [ -e "$m/match.pgn" ] || [ -e "$m/match.log" ]; then echo "REFUSED: $name was run already"; exit 3; fi
  if [ -e "$ops" ] && [ ! -e "$ops/exit.txt" ]; then echo "REFUSED: a start of $name has not ended, or it was killed (verdict.sh says what to do)"; exit 3; fi
  if [ -e "$ops" ]; then case $(cat "$ops/exit.txt") in 2|4|5|6|97) ;; *) echo "REFUSED: the start of $name failed (exit $(cat "$ops/exit.txt")). Run verdict.sh, it is HELD"; exit 3;; esac; fi
  if [ -e "$ops" ]; then old=$ops-refused-$(date -u +%Y%m%dT%H%M%SZ); mv "$ops" "$old"; [ -e "$m/monitor" ] && mv "$m/monitor" "$old/"; fi
  mkdir -p "$m"; mkdir "$ops" || exit 3
  date -u +"requested %Y-%m-%dT%H:%M:%SZ" | tee "$ops/session.txt"
  GH_REPO=coeusyk/chess-engine python3 repo/tools/ci_gate.py $(cat commits.txt) > "$ops/ci-gate.txt" 2>&1 \
    || { cat "$ops/ci-gate.txt"; echo 5 > "$ops/exit.txt"; echo "REFUSED: the checks have not all completed and passed"; exit 5; }
  flock -x -E 4 -w 3600 "$VEX_LOCK" bash "$0" "$name" inside; code=$?
  date -u +"released %Y-%m-%dT%H:%M:%SZ exit $code" | tee -a "$ops/session.txt"; echo "$code" > "$ops/exit.txt"; exit "$code"
fi
bash verify_run.sh || exit 6
python3 "$quiet" check > "$ops/quiet-check.txt" || { cat "$ops/quiet-check.txt"; exit 4; }
bash watch.sh "$name" "$limit" > "$ops/watch.txt" 2>&1 &
watcher=$!
export VEX_RUN_DIR="$(wslpath -w "$run")" VEX_MATCH_NAME=$name WSLENV="VEX_RUN_DIR:VEX_MATCH_NAME:JAVA:CUTECHESS:VEX_PYTHON_WIN:VEX_EXTERNAL_ENGINES"
cd repo
python3 "$quiet" record "$ops/wsl-busy.jsonl" -- python3 tools/run_with_monitor.py --out-dir "$m/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$run/$launcher")" > "$ops/console.txt" 2>&1; code=$?
kill "$watcher" 2>/dev/null
cd "$run"
[ ! -e "$m/match.log" ] || (cd "$m" && sha256sum match.log match.pgn) > "$ops/evidence.sha256"
python3 "$quiet" judge "$m/monitor" "$ops/wsl-busy.jsonl" > "$ops/host.json" 2>&1
bash verify_run.sh > "$ops/verify.txt" 2>&1 || { mv "$ops/verify.txt" "$ops/changed.txt"; code=7; }  # matches.py holds the run for it, however it ended
exit "$code"
