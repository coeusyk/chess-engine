#!/bin/bash
# The native Windows session: start-up, memory, heap growth, and speed with and without the vector module. About 35 minutes. Needs the owner's word.
#   bash native_session.sh N        from the run folder of prepare_run.sh. N is 1, or 2 after a void session 1. A third session needs a new decision
# A HELD or killed session can be repeated only after a demonstrated cause outside the engines or the owner's word, in native/session-1/cause.txt and owner.txt (matches.py
# says how). After the cause "network" session 2 measures the released evaluators. The assessment of h512_s8_a has ended then, whatever session 2 says about it.
# In a folder with the file REHEARSAL every part runs once instead of 7, 3 and 2 times.
# The frame is memory_session.sh of 2026-12-31. VEX_LOCK: the host lock. VEX_PWSH: Windows PowerShell 7. VEX_PYTHON_WIN and JAVA_HOME_WIN: Windows paths.
# Exit 0: all limits kept. 1: a limit is missed. 4, 5 and 97: VOID, nothing counts. 3: HELD, the run folder is not the prepared one. Anything else: HELD, a step failed.
set -eu
run=$(cd "$(dirname "$0")" && pwd); cd "$run"
case ${1:-} in 1|2) ;; *) echo "usage: native_session.sh 1|2" >&2; exit 2;; esac
s=native/session-$1 quiet=repo/docs/engineering/investigations/2026-12-22-h512-output-heads-data/quiet_host.py
tool=repo/docs/engineering/investigations/2027-01-01-default-network-assessment-data/native.py
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$s/session.txt"; }
ended() { echo "$2" | tee "$s/verdict.txt"; exit "$1"; }

[ ! -e REHEARSAL ] || grep -q ' \./REHEARSAL$' SHA256SUMS || { echo "REFUSED: prepare_run.sh did not make this a rehearsal folder" >&2; exit 2; }
case ${2:-} in
  "")
    [ ! -e "$s" ] || { echo "session $1 already exists" >&2; exit 2; }
    [ "$1" = 1 ] || python3 "$(dirname "$tool")/matches.py" second-session native/session-1 || { echo "session 2 is only for a session 1 that is void, or HELD or killed with a written cause that allows it" >&2; exit 2; }
    mkdir -p native; mkdir "$s"
    exec flock -x -w 3600 "$VEX_LOCK" bash "$0" "$1" locked;;
  locked)
    bash verify_run.sh || ended 3 "HELD: a file is not the registered one, nothing started"
    python3 "$quiet" check > "$s/quiet-check.txt" || ended 4 "VOID: the host was not quiet, nothing started"
    stamp "host quiet for 60 s"; code=0
    python3 "$quiet" record "$s/wsl-busy.jsonl" -- python3 tools/run_with_monitor.py --out-dir "$s/monitor" --min-free-mib 4096 -- bash "$0" "$1" inside || code=$?
    stamp "session ended with status $code"
    [ "$code" != 97 ] || ended 97 "VOID: the host gate failed, nothing was measured"
    [ "$code" = 0 ] || ended 6 "HELD: a step failed with status $code. The last lines of session.txt and of the consoles name it. Not repeated before the cause is written down"
    bash verify_run.sh || ended 3 "HELD: the run folder changed during the session"
    python3 "$quiet" judge "$s/monitor" "$s/wsl-busy.jsonl" > "$s/host.json" || { grep -q '"valid": false' "$s/host.json" && ended 5 "VOID: the host was disturbed"; ended 6 "HELD: there is no host record"; }
    python3 "$tool" report "$s" > "$s/report.json" && ended 0 "PASS: every limit is kept, report.json has the figures"
    [ -s "$s/report.json" ] || ended 6 "HELD: the report could not be made"
    ended 1 "FAIL: a limit is missed, report.json names the network";;
esac

native() { "$VEX_PWSH" -NoProfile -Command "\$env:PATH='$JAVA_HOME_WIN\\bin;'+\$env:PATH; $1; exit \$LASTEXITCODE" < /dev/null; }
python3 "$tool" variants "$s" > "$s/groups.txt"
if [ -e REHEARSAL ]; then pairs=1 plain=0 heaps=1; else pairs=7 plain="0 1 2" heaps="1 2"; fi
native "./tools/native-bench-pairs.ps1 -Variants $s/pairs.json -OutDir $s/pairs -Pairs $pairs -Depth 13 -MinFreeMiB 4096" > "$s/pairs-console.txt" 2>&1
stamp "bench with the vector module done"
# native-bench-pairs.ps1 always adds the module, so the benches without it are started directly. Every arm is first once.
arms=(classical empyrean-1 h512_s8_a)
for round in $plain; do
  for k in 0 1 2; do
    arm=${arms[$(((round + k) % 3))]}; more=""; [ "$arm" = classical ] || more="--eval-type NNUE --eval-file $arm.nnue"
    echo "=== ROUND=$round ARM=$arm" >> "$s/plain-bench.txt"
    native "& java -jar new.jar --bench 13 $more 2>&1 | Out-String" >> "$s/plain-bench.txt"
  done
done
stamp "bench without the vector module done"
while read -r group rounds <&3; do
  native "./mem-series.ps1 -Variants $s/$group.json -OutFile $s/$group-results.json -Rounds $rounds" > "$s/$group-console.txt" 2>&1
  stamp "$group done"
done 3< "$s/groups.txt"
for round in $heaps; do
  native "& '$VEX_PYTHON_WIN' -I native.py heap . $s/heap '$JAVA_HOME_WIN' new-network-r$round" >> "$s/heap-console.txt" 2>&1
  stamp "heap growth $round done"
done
