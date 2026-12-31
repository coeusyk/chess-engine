#!/bin/bash
# Starts cost.py when no chess engine on Windows and no review has used the processor for 40 seconds. Gives up at the limit (minutes) with exit 3.
cd "$(dirname "$0")"; end=$(( $(date +%s) + $1 * 60 )); q=0
busy() { powershell.exe -NoProfile -Command '$n="stockfish-8-x86-64-bmi2","stockfish-windows-x86-64-avx2","java","cutechess-cli"; $f={ ((Get-Process | ? { $_.Name -like "stockfish*" -or $_.Name -in $n }) | Measure-Object CPU -Sum).Sum }; $a=& $f; Start-Sleep 20; $b=& $f; [int](($b-$a)*10)' 2>/dev/null | tr -d '\r'; }
while [ $q -lt 2 ]; do
  [ "$(date +%s)" -ge $end ] && { echo "host not free in time"; exit 3; }
  b=$(busy); if [ "${b:-999}" -le 10 ] && ! pgrep -x agy > /dev/null && ! pgrep -f "jars/|stockfish" > /dev/null; then q=$((q+1)); else q=0; sleep 20; fi
done
echo "start $(date -u +%T) load $(cut -d' ' -f1 /proc/loadavg)"; $PY12 cost.py 1 rc/cost-trial.jsonl > /dev/null || exit 1; $PY12 cost.py ${2:-8} rc/cost.jsonl || exit 1
echo "end $(date -u +%T) load $(cut -d' ' -f1 /proc/loadavg) engines busy $(busy)"
