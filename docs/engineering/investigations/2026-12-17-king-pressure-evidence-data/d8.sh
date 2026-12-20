#!/bin/bash
# Production search at depth 8 on every labelled position, three single-threaded processes at nice 10.
W="$1"; CPS=$(cat "$2"); cd "$W" || exit 1
for k in 0 1 2; do
  awk -v k=$k '(NR-1)%3==k' fens.txt > "fens$k.txt"
  nice -n 10 java --add-modules jdk.incubator.vector -Xmx1g -cp "h/dev:dev/cls:$CPS" SearchDump "fens$k.txt" "out/d8_$k.tsv" 1 100000 8 > "out/d8_$k.log" 2>&1 &
done
wait
for k in 0 1 2; do awk -v k=$k 'BEGIN{OFS="\t"}{$1=$1*3+k; print}' "out/d8_$k.tsv"; done | sort -n > out/d8.tsv
wc -l out/d8.tsv
