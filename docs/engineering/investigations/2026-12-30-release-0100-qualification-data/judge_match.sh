#!/usr/bin/env bash
# Applies the registered rules to one finished release match. Read it only after the match has ended.   bash judge_match.sh A|B|C
# judge_screen.sh of 2026-12-29-draw-rules-candidate-data with two changes: the outcomes of release_outcome.py, and the attribution of faults.
# Lies in the run folder beside repo/, and the match in A/, B/ or C/. Needs A-ops/exit.txt of run_match.sh.
# Order: is the run complete, was the host quiet, faults and time losses by side, then the outcome. Held comes before void, so that harm done
# by the change cannot end as a void run. The fault pattern is that of watch_match.sh.
# Every loss on time is attributed before the score is read (section 5 of the document): it stays hidden until A-ops/attribution.txt exists.
set -u
case "${1:-}" in A|B|C) ;; *) echo "usage: judge_match.sh A|B|C"; exit 2;; esac
run=$(cd "$(dirname "$0")" && pwd) m=$run/$1 ops=$run/$1-ops
[ -e "$ops/exit.txt" ] || { echo "NOT ENDED"; exit 1; }
{
  code=$(cat "$ops/exit.txt"); echo "match $1, runner exit $code"
  state=$(python3 -c 'import json,sys; c=json.load(open(sys.argv[1])).get("completion",{}); print(c.get("state"), c.get("games"), c.get("complete_pairs"))' "$m/provenance.json" 2>/dev/null); echo "completion $state"
  python3 "${QUIET_HOST:-$run/quiet_host.py}" judge "$m/monitor" "$ops/wsl-busy.jsonl" > "$ops/host.json"; host=$?; echo "host valid: $([ "$host" -eq 0 ] && echo yes || echo no)"; tr -d '\n' < "$ops/host.json"; echo
  [ -e "$ops/stop-requested.txt" ] && cat "$ops/stop-requested.txt"
  new=$(grep -cE '\(NEW vs OLD\): 0-1 \{White loses on time|\(OLD vs NEW\): 1-0 \{Black loses on time' "$m/match.log")
  old=$(grep -cE '\(NEW vs OLD\): 1-0 \{Black loses on time|\(OLD vs NEW\): 0-1 \{White loses on time' "$m/match.log")
  fatal=$(grep -E "disconnects|connection stalls|illegal move" "$m/match.log"); faults=$(printf '%s' "$fatal" | grep -c .)
  echo "time losses NEW $new, OLD $old. lines with a crash, stall or illegal move: $faults"; [ -n "$fatal" ] && echo "$fatal"
  if [ "$faults" -gt 0 ] || [ "$new" -gt 5 ]; then echo "HELD: a fault or time losses of NEW have to be explained first, no verdict"
  elif [ "$code" != 0 ] || [ "${state%% *}" != COMPLETE_CAP ] || [ "$host" -ne 0 ] || [ "$old" -gt 5 ]; then echo "VOID: no verdict, and no game is counted"
  elif [ $((new + old)) -gt 0 ] && [ ! -s "$ops/attribution.txt" ]; then echo "ATTRIBUTION MISSING: write $1-ops/attribution.txt from the records of the run, the score is not read before"
  else
    [ -s "$ops/attribution.txt" ] && { echo "attribution:"; cat "$ops/attribution.txt"; }
    python3 "$run/repo/docs/engineering/investigations/2026-12-30-release-0100-qualification-data/release_outcome.py" "$1" "$m/match.pgn"
    [ "$new" -eq 0 ] || echo "A loss of NEW on time that is attributed to the engine blocks the release, whatever the outcome above"
  fi
} | tee "$ops/verdict.txt"
