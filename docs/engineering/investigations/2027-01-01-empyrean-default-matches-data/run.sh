#!/bin/bash
# The three matches of README.md. Every start needs the owner's explicit word. This file is not that word.
#   bash run.sh prepare RUN_DIR BASE_RUN [EARLIER]   from a clean checkout of the registration. BASE_RUN is the run folder of the assessment with its external-verdict.json. Plays nothing.
#                                            EARLIER is a run folder of this file before a repair: its matches that have a verdict are taken over as they are, VOID ones too
#   bash run.sh play NAME                    from RUN_DIR: sprt-plain, sprt-module or long, or NAME-2, the one repetition of a void match
#   bash run.sh judge NAME                   from RUN_DIR, after the match: who played, the vector module, adjudications, then the verdict. It is made once
# Settings as for run_match.sh and verdict.sh of the assessment: VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN, JAVA (folder of the JDK), JAVA_HOME_WIN, CUTECHESS, PY12, STOCKFISH
# Exit of play: 2 unknown name. 3 not the next step, played already, or no void match to repeat. 4 the host is not quiet. 5 the checks on GitHub have not passed. 6 the folder
# is not the prepared one. 8 the vector check before the match failed. 97 the host gate failed. In all of these nothing was played, and the start may be tried again.
# 7: the folder changed during the match. Exit of judge: 0 a verdict, 3 HELD or VOID.
set -u
what=${1:-} name=${2:-}
data=docs/engineering/investigations/2027-01-01-empyrean-default-matches-data assess=docs/engineering/investigations/2027-01-01-default-network-assessment-data

if [ "$what" = prepare ]; then
  set -e
  root=$(git rev-parse --show-toplevel) run=$(realpath -m "$2") base=$(realpath "$3") earlier=${4:+$(realpath "$4")}; cd "$root"
  [ ! -e "$run" ] || { echo "$run exists" >&2; exit 2; }
  [ -z "$(git status --porcelain)" ] || { echo "the checkout has changes that are not committed" >&2; exit 2; }
  tag=6f3edc0646d6a135f6de2bc9c64c24a968e891a1 registration=$(git rev-parse HEAD)
  git diff --quiet "$tag" "$registration" -- 'engine-*' pom.xml networks || { echo "the engine differs from v0.10.0" >&2; exit 2; }
  (cd "$base" && bash verify_run.sh); [ -z "$earlier" ] || (cd "$earlier" && bash verify_run.sh)
  python3 -c "import json,sys; sys.exit(not json.load(open(sys.argv[1]))['network_against_classical_on_the_same_50_openings']['v0.10.0-empyrean-1']['stronger'])" "$base/external-verdict.json" \
    || { echo "REFUSED: Empyrean I has not met the external criterion" >&2; exit 2; }
  mkdir -p "$run/adjudication-tables"
  git clone -q --no-hardlinks --config core.autocrlf=false "$root" "$run/repo"; git -C "$run/repo" checkout -q --detach "$registration"; git -C "$run/repo" remote remove origin
  cp "$base"/{new.jar,empyrean-1.nnue,noob_3moves.epd,verify_run.sh,watch.sh} "$data/run.sh" "$data/launch.ps1" "$run/"; cp "$base"/adjudication-tables/* "$run/adjudication-tables/"
  (cd "$run" && grep -E ' \./(new\.jar|empyrean-1\.nnue|noob_3moves\.epd|verify_run\.sh|watch\.sh|adjudication-tables/.*)$' "$base/SHA256SUMS" | sha256sum -c --quiet)
  printf '%s\n' "$registration" "$tag" > "$run/commits.txt"; cd "$run/repo"
  for name in sprt-plain sprt-plain-2 sprt-module sprt-module-2 long long-2; do
    if [ -n "$earlier" ] && [ -s "$earlier/$name-ops/verdict.txt" ]; then
      if grep -q '^HELD' "$earlier/$name-ops/verdict.txt"; then echo "FAILED: $name is HELD in the earlier folder" >&2; exit 1; fi
      cp -r "$earlier/$name" "$earlier/$name"-ops* "$run/"; [ ! -s "$run/$name-ops/evidence.sha256" ] || (cd "$run/$name" && sha256sum -c --quiet "../$name-ops/evidence.sha256")
      echo "taken over: $name, $(head -1 "$run/$name-ops/verdict.txt" | cut -d: -f1)"; continue
    fi
    mkdir "$run/$name"
    VEX_RUN_DIR="$(wslpath -w "$run")" VEX_MATCH_NAME=$name WSLENV="VEX_RUN_DIR:VEX_MATCH_NAME:JAVA:CUTECHESS" "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$run/launch.ps1")" -Prepare \
      < /dev/null > "$run/$name/prepare.txt" 2>&1 || { echo "FAILED: $name"; tail -5 "$run/$name/prepare.txt"; exit 1; }
  done
  # sprt.ps1 writes its record of the network again after the match, so that file is no part of the prepared folder.
  cd "$run"; find . -path ./repo -prune -o -type f ! -name SHA256SUMS ! -name '*.provenance.json' -print | sort | xargs sha256sum > SHA256SUMS; bash verify_run.sh
  echo "ready: registration $registration, $(wc -l < SHA256SUMS) files"; exit 0
fi

run=$(cd "$(dirname "$0")" && pwd); cd "$run"
m=$run/$name ops=$run/$name-ops quiet=$run/repo/docs/engineering/investigations/2026-12-22-h512-output-heads-data/quiet_host.py
case $name in
  sprt-plain|sprt-plain-2) limit=11700 module=without;;
  sprt-module|sprt-module-2) limit=7200 module=with;;
  long|long-2) limit=14400 module=with;;
  *) echo "unknown name: $name" >&2; exit 2;;
esac
verdict_of() { { cat "$1-2-ops/verdict.txt" || cat "$1-ops/verdict.txt"; } 2>/dev/null | head -1 | cut -d: -f1; }
windows_python() { "$VEX_PWSH" -NoProfile -Command "\$env:PATH='$JAVA_HOME_WIN\\bin;'+\$env:PATH; & '$VEX_PYTHON_WIN' $*; exit \$LASTEXITCODE" < /dev/null; }
vector() { windows_python "repo/$data/vector_check.py" "$1" "$2" "'$JAVA_HOME_WIN\\bin'" "$module"; }

if [ "$what" = play ] && [ "${3:-}" != inside ]; then
  case $name in
    *-2) grep -q '^VOID' "${name%-2}-ops/verdict.txt" 2>/dev/null || { echo "REFUSED: ${name%-2} was not void"; exit 3; };;
    sprt-module) case $(verdict_of sprt-plain) in H1|H0|UNDECIDED) ;; *) echo "REFUSED: sprt-plain has no verdict"; exit 3;; esac;;
    long) [ "$(verdict_of sprt-module)" = H1 ] || { echo "REFUSED: sprt-module has not passed"; exit 3; };;
  esac
  if [ -e "$m/match.pgn" ] || [ -e "$m/match.log" ]; then echo "REFUSED: $name was run already"; exit 3; fi
  if [ -e "$ops" ]; then
    case $(cat "$ops/exit.txt" 2>/dev/null) in 4|5|6|8|97) ;; *) echo "REFUSED: an earlier start of $name failed or has not ended"; exit 3;; esac
    old=$ops-refused-$(date -u +%Y%m%dT%H%M%SZ); mv "$ops" "$old"; [ ! -e "$m/monitor" ] || mv "$m/monitor" "$old/"
  fi
  mkdir "$ops" || exit 3
  date -u +"requested %Y-%m-%dT%H:%M:%SZ" | tee "$ops/session.txt"
  GH_REPO=coeusyk/chess-engine python3 repo/tools/ci_gate.py $(cat commits.txt) > "$ops/ci-gate.txt" 2>&1 || { cat "$ops/ci-gate.txt"; echo 5 > "$ops/exit.txt"; exit 5; }
  flock -x -E 4 -w 600 "$VEX_LOCK" bash "$0" play "$name" inside; code=$?
  date -u +"released %Y-%m-%dT%H:%M:%SZ exit $code" | tee -a "$ops/session.txt"; echo "$code" > "$ops/exit.txt"; exit "$code"
fi

if [ "$what" = play ]; then
  bash verify_run.sh || exit 6
  vector probe "$name/arguments.json" > "$ops/vector-before.txt" 2>&1 || { tail -40 "$ops/vector-before.txt"; exit 8; }
  # The start check below reads busy threads, and the final judge reads the load. A load that stands still above its limit would void the match at its end.
  # The vector check itself raises the load, so it gets three minutes to fall. The limit stays.
  for _ in $(seq 18); do python3 -c "import os,sys; sys.exit(os.getloadavg()[0] >= 0.5)" && break; sleep 10; done
  python3 -c "import os,sys; sys.exit(os.getloadavg()[0] >= 0.5)" || { echo "the load is $(cut -d' ' -f1 /proc/loadavg)"; exit 4; }
  python3 "$quiet" check > "$ops/quiet-check.txt" || { cat "$ops/quiet-check.txt"; exit 4; }
  bash watch.sh "$name" "$limit" > "$ops/watch.txt" 2>&1 & watcher=$!
  case $name in sprt*) vector live "$name" > "$ops/vector-live.txt" 2>&1 & esac
  export VEX_RUN_DIR="$(wslpath -w "$run")" VEX_MATCH_NAME=$name WSLENV="VEX_RUN_DIR:VEX_MATCH_NAME:JAVA:CUTECHESS"
  cd repo
  python3 "$quiet" record "$ops/wsl-busy.jsonl" -- python3 tools/run_with_monitor.py --out-dir "$m/monitor" --min-free-mib 8192 --process-top 15 -- \
    "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$run/launch.ps1")" > "$ops/console.txt" 2>&1; code=$?
  kill "$watcher" 2>/dev/null; cd "$run"
  [ ! -e "$m/match.log" ] || (cd "$m" && sha256sum match.log match.pgn) > "$ops/evidence.sha256"
  python3 "$quiet" judge "$m/monitor" "$ops/wsl-busy.jsonl" > "$ops/host.json" 2>&1
  bash verify_run.sh > "$ops/verify.txt" 2>&1 || { mv "$ops/verify.txt" "$ops/changed.txt"; code=7; }
  exit "$code"
fi

[ "$what" = judge ] || { echo "play or judge?" >&2; exit 2; }
[ -e "$ops/exit.txt" ] || { echo "$name has not ended" >&2; exit 2; }
[ "${3:-}" = inside ] || exec flock -s -w 3600 "$VEX_LOCK" bash "$0" judge "$name" inside
if [ -s "$ops/verdict.txt" ] && ! { grep -q '^HELD' "$ops/verdict.txt" && [ -s "$ops/cause.txt" ]; }; then cat "$ops/verdict.txt"; grep -qE '^(HELD|VOID)' "$ops/verdict.txt" && exit 3; exit 0; fi
if [ -e "$m/match.pgn" ] && [ ! -s "$ops/verdict.txt" ]; then  # a judge that was interrupted starts its checks again
  # A wrong setting of this shell must not make a verdict. Nothing is written before these answer.
  "$VEX_PWSH" -NoProfile -Command "\$ErrorActionPreference='Stop'; & '$VEX_PYTHON_WIN' --version; & '$JAVA_HOME_WIN\\bin\\java.exe' -version; exit \$LASTEXITCODE" < /dev/null > "$ops/tools.txt" 2>&1 \
    || { echo "NO VERDICT: VEX_PWSH, VEX_PYTHON_WIN or JAVA_HOME_WIN is not set right" >&2; exit 2; }
  printf 'setoption name SyzygyPath value adjudication-tables\nisready\nquit\n' | "$STOCKFISH" | grep -q 'Found 145 WDL and 145 DTZ' || { echo "NO VERDICT: Stockfish does not find the tables" >&2; exit 2; }
  echo "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0  $STOCKFISH" | sha256sum -c --quiet && "$PY12" -c "import chess" || { echo "NO VERDICT: STOCKFISH or PY12 is not set right" >&2; exit 2; }
  case $name in
    sprt*) windows_python repo/tools/evaluator_check.py --manifest "$name/arguments.json" --pgn "$name/match.pgn" \
             --network-sha256 NEW=490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748 --limit 800 > "$ops/evaluator.txt" 2>&1
           "$PY12" repo/docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification-data/adjudication_check.py --pgn "$name/match.pgn" --stockfish "$STOCKFISH" \
             --syzygy adjudication-tables --alpha 0.05 --out "$ops/adjudication.json" > "$ops/adjudication-console.txt" 2>&1;;
    *) python3 "repo/$data/judge.py" players . "$name" > "$ops/evaluator.txt" 2>&1;;
  esac
  vector probe "$name/arguments.json" > "$ops/vector-after.txt" 2>&1
fi
PYTHONDONTWRITEBYTECODE=1 python3 "repo/$data/judge.py" verdict . "$name" > "$ops/verdict.txt"; code=$?
[ -s "$ops/verdict.txt" ] || { echo "HELD: the verdict could not be made, see the error above" | tee "$ops/verdict.txt"; exit 3; }
cat "$ops/verdict.txt"; exit $code
