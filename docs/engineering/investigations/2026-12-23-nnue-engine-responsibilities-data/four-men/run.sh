#!/bin/bash
# The one run of docs/superpowers/plans/2026-12-23-four-man-endings.md, under the exclusive host reservation (reserve.py x cpu ...).
#   run.sh SYZYGY_DIR JAR H512_S8_A EMPYREAN_1 OUT_DIR
# PY12 is Python 3.12.8 with python-chess 1.11.2, STOCKFISH the pinned Stockfish 19.
set -eu
tables=$1 jar=$2 h512=$3 empyrean=$4 out=$5
here=$(dirname "$0") quiet=$(dirname "$0")/../../2026-12-22-h512-output-heads-data/quiet_host.py
[ ! -e "$out" ] || { echo "already run" >&2; exit 2; }
(cd "$here" && sha256sum -c --quiet positions.SHA256SUMS)
! pgrep -f "[-]jar .*engine|[c]utechess|[s]tockfish" > /dev/null || { echo "an engine is running" >&2; exit 3; }
free=$("/mnt/c/Program Files/PowerShell/7/pwsh.exe" -NoProfile -Command "[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" | tr -d "\r")
echo "Windows free memory: $free MiB"
[ "$free" -ge 4096 ] || { echo "not enough free memory" >&2; exit 4; }
python3 "$quiet" check
mkdir -p "$out"
"$PY12" -I "$here/four_men.py" start "$tables" "$jar" "$h512" "$empyrean" "$STOCKFISH" | tee "$out/start.txt"
date -u +"%Y-%m-%dT%H:%M:%SZ run start" | tee "$out/run.txt"
python3 "$quiet" record "$out/host.jsonl" -- "$PY12" -I "$here/four_men.py" run "$tables" "$here/positions.tsv" "$jar" "$h512" "$empyrean" "$STOCKFISH" "$out/games.jsonl" | tee -a "$out/run.txt"
date -u +"%Y-%m-%dT%H:%M:%SZ run end" | tee -a "$out/run.txt"
