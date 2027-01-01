#!/usr/bin/env bash
# Runs the registered launch command of stage-b/match/launch-note.md once, detached from the terminal.
# Needs VEX_LOCK, VEX_PWSH, RUN (WSL path of the match folder), and VEX_STAGEB_DIR, JAVA, CUTECHESS passed on through WSLENV.
# The working directory is the folder that holds tools/.
set -u
ops="$RUN/../match-ops"
[ -e "$RUN/match.pgn" ] && { echo "REFUSED: a PGN exists already"; exit 3; }
[ -e "$ops/exit.txt" ] && { echo "REFUSED: this match was run already"; exit 3; }

# Private snapshots of the WSL side, every 5 minutes, beside the --process-top record of Windows.
( while [ ! -e "$ops/exit.txt" ]; do
    { date -u +%Y-%m-%dT%H:%M:%SZ; free -m; ps -eo rss,comm --sort=-rss | head -8; echo; } >> "$ops/wsl-snapshots.txt"
    sleep 300
  done ) &

date -u +"requested %Y-%m-%dT%H:%M:%SZ" | tee "$ops/session.txt"
flock -x -w 3600 "$VEX_LOCK" python3 tools/run_with_monitor.py --out-dir "$RUN/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$RUN/launch.ps1")"
code=$?
date -u +"released %Y-%m-%dT%H:%M:%SZ exit $code" | tee -a "$ops/session.txt"
echo "$code" > "$ops/exit.txt"
kill %1 2>/dev/null
exit "$code"
