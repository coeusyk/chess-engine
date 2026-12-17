#!/bin/bash
# Depth-8 searches of the two further control pairs, two processes per build at nice 10.
W="$1"; CPS=$(cat "$2"); cd "$W" || exit 1
for v in b469 c469 b386 c386; do
  javac --add-modules jdk.incubator.vector -nowarn -cp "$v/cls:$CPS" -d "h/$v" SearchDump.java 2> "out/c8_$v.javac" || { echo "does not compile against $v"; grep error "out/c8_$v.javac" | head -3; continue; }
  for k in 0 1; do
    nice -n 10 java --add-modules jdk.incubator.vector -Xmx1g -cp "h/$v:$v/cls:$CPS" SearchDump "half$k.txt" "out/c8_${v}_$k.tsv" 1 100000 8 > "out/c8_${v}_$k.log" 2>&1 &
  done
done
wait
for v in b469 c469 b386 c386; do
  for k in 0 1; do awk -v k=$k 'BEGIN{OFS="\t"}{$1=$1*2+k; print}' "out/c8_${v}_$k.tsv"; done | sort -n | cut -f2 > "out/c8_$v.txt"
done
wc -l out/c8_*69.txt out/c8_*86.txt
