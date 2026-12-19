#!/bin/bash
# Untraced UCI results of a plain candidate jar and of its diagnostic build with an empty switch list, on the three
# positions (the registered re-search). Usage (from the job folder): identity.sh LETTER PLAIN_JAR DIAG_JAR OUTDIR
# Compares every "info" line except nps, time and hashfull, and the bestmove line.
set -eu
L=$1 PLAIN=$2 DIAG=$3 OUT=$4
mkdir -p "$OUT"
NET=step1/empyrean-1.nnue
declare -A FEN=(
 [60]="8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1"
 [438]="k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1"
 [src3]="3N3K/B2bRB2/1Qp4p/1R1pppp1/1P2k3/r3pNP1/2P1P3/b2r3q w - - 0 1")
: > "$OUT/empty-list.txt"
for k in 60 438 src3; do
  python -I b-work/scripts/run_search.py "$PLAIN" $NET nnue "${FEN[$k]}" "$OUT/$L-plain-$k" &
  python -I b-work/scripts/run_search.py "$DIAG" $NET nnue "${FEN[$k]}" "$OUT/$L-diag-$k" "diag.off.file=$OUT/empty-list.txt" diag.off.mode=both &
done
wait
norm() { grep -E "^(info depth|info nodes|bestmove)" "$1" | sed -E 's/ nps [0-9]+//; s/ time [0-9]+//; s/ hashfull [0-9]+//'; }
for k in 60 438 src3; do
  if diff <(norm "$OUT/$L-plain-$k.out") <(norm "$OUT/$L-diag-$k.out") > /dev/null; then
    echo "$L $k identical ($(norm "$OUT/$L-plain-$k.out" | wc -l) lines)"
  else
    echo "$L $k DIFFERENT"
  fi
done
