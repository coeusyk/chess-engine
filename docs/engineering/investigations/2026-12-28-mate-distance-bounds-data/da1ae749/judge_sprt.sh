#!/usr/bin/env bash
# Applies the registered rule to one finished SPRT. Read it only after the match has ended.   bash judge_sprt.sh gain|classical
# Needs exit.txt of run_match.sh. Held comes before void, as registered. classical/launch.ps1 starts only when gain-ops/verdict.txt says ACCEPTED.
set -u
run=$(cd "$(dirname "$0")" && pwd) m=$run/$1 ops=$run/$1-ops
[ -e "$ops/exit.txt" ] || { echo "NOT ENDED"; exit 1; }
{
  code=$(cat "$ops/exit.txt"); echo "runner exit $code"
  stopped=""; [ -e "$ops/stop-requested.txt" ] && stopped=yes && cat "$ops/stop-requested.txt"
  state=$(python3 "$run/repo/tools/match_validation.py" --log "$m/match.log" --pgn "$m/match.pgn" --expected-games 8000 --sprt --max-unterminated 6 ${stopped:+--stop-requested} --print-score 2>&1)
  echo "$state"
  python3 "${QUIET_HOST:-$run/quiet_host.py}" judge "$m/monitor" "$ops/wsl-busy.jsonl" > "$ops/host.json"; host=$?; echo "host valid: $([ "$host" -eq 0 ] && echo yes || echo no)"; tr -d '\n' < "$ops/host.json"; echo
  late=$(grep -c "loses on time" "$m/match.log"); faults=$(grep -cE "disconnects|connection stalls|illegal move" "$m/match.log")
  end=$(grep '^SPRT:' "$m/match.log" | tail -1 | tr -d '\r'); echo "time losses $late. lines with a crash, stall or illegal move: $faults"; echo "$end"
  if [ "$faults" -gt 0 ] || [ "$late" -gt 10 ]; then echo "verdict HELD: to be explained first"
  elif [ "$host" -ne 0 ]; then echo "verdict VOID: the host was disturbed, and no game is counted"
  elif [ -n "$stopped" ]; then echo "verdict INCOMPLETE: stopped before a boundary"
  elif [ "$code" != 0 ]; then echo "verdict VOID: the runner failed, and no game is counted"
  elif grep -q COMPLETE_BOUNDARY <<< "$state" && [[ $end == *"H1 was accepted" ]]; then echo "verdict ACCEPTED: H1 in a valid run"
  elif grep -q COMPLETE_BOUNDARY <<< "$state" && [[ $end == *"H0 was accepted" ]]; then echo "verdict REJECTED: H0 in a valid run"
  elif grep -q COMPLETE_CAP <<< "$state"; then echo "verdict INCONCLUSIVE: 8,000 games without a boundary, not accepted"
  else echo "verdict UNCLEAR: read the validator's answer"
  fi
} | tee "$ops/verdict.txt"
