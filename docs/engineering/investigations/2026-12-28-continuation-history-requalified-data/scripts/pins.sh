#!/usr/bin/env bash
# The probes behind the three recaptured best moves: the tablebase, and the UCI engine at growing depths. pins.sh JAR
for fen in "8/3P4/8/8/8/8/8/3K1k2 w - - 0 1" "4k3/8/8/8/8/8/8/4KQ2 w - - 0 1" "8/4k3/8/4P3/8/8/R7/4K3 w - - 0 1"; do
  echo "== $fen"
  curl -s --get https://tablebase.lichess.ovh/standard --data-urlencode "fen=$fen" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print("tablebase", d["category"], "dtz", d["dtz"], "dtm", d["dtm"])
for m in d["moves"]:
    if m["uci"] in ("d1d2", "d7d8q", "f1b5", "f1f6", "a2e2", "a2a6"):
        print("  after", m["uci"], "opponent", m["category"], "dtz", m["dtz"], "dtm", m["dtm"])'
  for depth in 8 9 10 12 14; do
    printf 'depth %s ' "$depth"
    coproc E { java -jar "$1" 2>/dev/null; }
    printf 'uci\nsetoption name Hash value 64\nposition fen %s\ngo depth %s\n' "$fen" "$depth" >&"${E[1]}"
    while read -r line <&"${E[0]}"; do
      case $line in "info depth"*" score "*) last=$line ;; bestmove*) break ;; esac
    done
    echo quit >&"${E[1]}"; wait
    echo "${line%% ponder*} $(grep -o 'score [a-z]* -\?[0-9]*' <<<"$last")"
  done
done
