#!/bin/bash
# Depth-8 searches of four builds on every labelled position, two processes per build at nice 10.
W="$1"; CPS=$(cat "$2"); cd "$W" || exit 1
for k in 0 1; do awk -v k=$k '(NR-1)%2==k' fens.txt > "half$k.txt"; done
for v in b51 c475 c472 stage0; do
  b=$v; pre=""; [ $v = stage0 ] && b=c475 && pre="ATK_WEIGHT_KNIGHT=5 ATK_WEIGHT_BISHOP=3 ATK_WEIGHT_ROOK=9 HANGING_PENALTY=52"
  javac --add-modules jdk.incubator.vector -nowarn -cp "$b/cls:$CPS" -d "h/$b" SearchDump.java 2> /dev/null
  for k in 0 1; do
    nice -n 10 java --add-modules jdk.incubator.vector -Xmx1g -cp "h/$b:$b/cls:$CPS" SearchDump "half$k.txt" "out/c8_${v}_$k.tsv" 1 100000 8 $pre > "out/c8_${v}_$k.log" 2>&1 &
  done
done
wait
for v in b51 c475 c472 stage0; do
  for k in 0 1; do awk -v k=$k 'BEGIN{OFS="\t"}{$1=$1*2+k; print}' "out/c8_${v}_$k.tsv"; done | sort -n | cut -f2 > "out/c8_$v.txt"
done
wc -l out/c8_*.txt
