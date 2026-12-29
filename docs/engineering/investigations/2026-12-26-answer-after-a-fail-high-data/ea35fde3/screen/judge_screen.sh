#!/usr/bin/env bash
# Applies the registered rule to the finished screen. Read it only after the match has ended.   bash judge_screen.sh
# Needs exit.txt of run_match.sh. Order: is the run complete, was the host quiet, faults and time losses by side, then the estimate.
# Held comes before void, so that harm done by the change cannot end as a void run. The fault pattern is that of watch_match.sh.
set -u
run=$(cd "$(dirname "$0")" && pwd) m=$run/screen ops=$run/screen-ops
[ -e "$ops/exit.txt" ] || { echo "NOT ENDED"; exit 1; }
{
  code=$(cat "$ops/exit.txt"); echo "runner exit $code"
  state=$(python3 -c 'import json,sys; c=json.load(open(sys.argv[1])).get("completion",{}); print(c.get("state"), c.get("games"), c.get("complete_pairs"))' "$m/provenance.json" 2>/dev/null); echo "completion $state"
  python3 "${QUIET_HOST:-$run/quiet_host.py}" judge "$m/monitor" "$ops/wsl-busy.jsonl" > "$ops/host.json"; host=$?; echo "host valid: $([ "$host" -eq 0 ] && echo yes || echo no)"; tr -d '\n' < "$ops/host.json"; echo
  [ -e "$ops/stop-requested.txt" ] && cat "$ops/stop-requested.txt"
  new=$(grep -cE '\(NEW vs OLD\): 0-1 \{White loses on time|\(OLD vs NEW\): 1-0 \{Black loses on time' "$m/match.log")
  old=$(grep -cE '\(NEW vs OLD\): 1-0 \{Black loses on time|\(OLD vs NEW\): 0-1 \{White loses on time' "$m/match.log")
  fatal=$(grep -E "disconnects|connection stalls|illegal move" "$m/match.log"); faults=$(printf '%s' "$fatal" | grep -c .)
  echo "time losses NEW $new, OLD $old. lines with a crash, stall or illegal move: $faults"; [ -n "$fatal" ] && echo "$fatal"
  if [ "$faults" -gt 0 ] || [ "$new" -gt 5 ]; then echo "HELD: a fault or time losses of NEW have to be explained first, no verdict"
  elif [ "$code" != 0 ] || [ "${state%% *}" != COMPLETE_CAP ] || [ "$host" -ne 0 ] || [ "$old" -gt 5 ]; then echo "VOID: no verdict, and no game is counted"
  else
    # The registered threshold is fixed at -9.2. The script's own threshold and verdict use the standard error of this run and are left out.
    python3 "$run/repo/docs/engineering/investigations/2026-12-25-mate-verification-data/tools/pair_screen.py" "$m/match.pgn" | grep -vE '^(threshold|verdict) ' | tee "$ops/estimate.txt"
    awk '$1 == "elo" {n++; e = $2} END {print "registered threshold -9.2"; if (n != 1) print "NO ESTIMATE: no verdict"; else print "verdict " (e < -9.2 ? "FAIL" : "PASS")}' "$ops/estimate.txt"
  fi
} | tee "$ops/verdict.txt"
