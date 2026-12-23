#!/bin/bash
# The one run of docs/superpowers/plans/2026-12-23-four-man-endings.md, under the exclusive host reservation (reserve.py x cpu ...).
#   run.sh SYZYGY_DIR JAR H512_S8_A EMPYREAN_1 OUT_DIR
# PY12 is Python 3.12.8 with python-chess 1.11.2, STOCKFISH the pinned Stockfish 19.
set -euo pipefail
tables=$1 jar=$2 h512=$3 empyrean=$4 out=$5
here=$(dirname "$0") quiet=$(dirname "$0")/../../2026-12-22-h512-output-heads-data/quiet_host.py
[ ! -e "$out" ] || { echo "already run" >&2; exit 2; }
(cd "$here" && sha256sum -c --quiet positions.SHA256SUMS)
! pgrep -f "[-]jar .*engine|[c]utechess|[s]tockfish" > /dev/null || { echo "an engine is running" >&2; exit 3; }
free=$("/mnt/c/Program Files/PowerShell/7/pwsh.exe" -NoProfile -Command "[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" | tr -d "\r")
echo "Windows free memory: $free MiB"
[ "$free" -ge 4096 ] || { echo "not enough free memory" >&2; exit 4; }
# The searches have a fixed node budget, so load costs time and changes no move (section 8). These limits only make sure that the run can finish.
read -r load _ < /proc/loadavg
available=$(($(sed -n "s/^MemAvailable: *\([0-9]*\) kB/\1/p" /proc/meminfo) / 1024))
echo "WSL load over one minute: $load, available memory: $available MiB"
awk -v x="$load" 'BEGIN { exit !(x <= 8) }' || { echo "too much load" >&2; exit 5; }
[ "$available" -ge 4096 ] || { echo "not enough available WSL memory" >&2; exit 6; }
mkdir -p "$out"
"$PY12" -I "$here/four_men.py" start "$tables" "$jar" "$h512" "$empyrean" "$STOCKFISH" | tee "$out/start.txt"
# Every 30 seconds: time, load over one minute, available WSL memory in MiB. host.jsonl has the busy share of the processors.
while :; do echo "$(date -u +%H:%M:%S) $(cut -d" " -f1 /proc/loadavg) $(($(sed -n "s/^MemAvailable: *\([0-9]*\) kB/\1/p" /proc/meminfo) / 1024))"; sleep 30; done > "$out/resources.txt" &
trap "kill $!" EXIT
date -u +"%Y-%m-%dT%H:%M:%SZ run start" | tee "$out/run.txt"
python3 "$quiet" record "$out/host.jsonl" -- "$PY12" -I "$here/four_men.py" run "$tables" "$here/positions.tsv" "$jar" "$h512" "$empyrean" "$STOCKFISH" "$out/games.jsonl" | tee -a "$out/run.txt"
date -u +"%Y-%m-%dT%H:%M:%SZ run end" | tee -a "$out/run.txt"
