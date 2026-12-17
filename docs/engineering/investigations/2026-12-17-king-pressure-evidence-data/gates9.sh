#!/bin/bash
# Step 9 of RULES.md. Usage: gates9.sh <dir> <classpath file> prepare | mates | error | screening
# <dir> holds the class folders dev/cls and cand/cls (build.sh), fens.txt, out/games.txt, labels.tsv and g9/.
# Two builds, four processes each at nice 10, fresh table for every position.
W="$1"; CPS=$(cat "$2"); STAGE="$3"; HERE=$(cd "$(dirname "$0")" && pwd); cd "$W" || exit 1
J="--add-modules jdk.incubator.vector"
search() { # name of the FEN list, depth
  for k in 0 1 2 3; do awk -v k=$k '(NR-1)%4==k' "g9/$1.fen" > "g9/$1.$k.fen"; done
  for v in dev cand; do
    mkdir -p "g9/h/$v"; javac $J -nowarn -cp "$v/cls:$CPS" -d "g9/h/$v" "$HERE/SearchDump.java" 2> /dev/null || return 1
    for k in 0 1 2 3; do
      nice -n 10 java $J -Xmx1g -cp "g9/h/$v:$v/cls:$CPS" SearchDump "g9/$1.$k.fen" "g9/$1.$v.$k.tsv" 1 1000000 "$2" > "g9/$1.$v.$k.log" 2>&1 &
    done
  done
  wait
  for v in dev cand; do
    for k in 0 1 2 3; do awk -v k=$k 'BEGIN{OFS="\t"}{$1=$1*4+k; print}' "g9/$1.$v.$k.tsv"; done | sort -n > "g9/$1.$v.tsv"
  done
}
PY="nice -n 10 uv run --quiet --no-project --with numpy python"
case "$STAGE" in
  prepare)
    cut -f1 g9/pool.tsv > g9/pool.fen; cut -f1 g9/mates.tsv > g9/mates.fen
    mkdir -p g9/h/dev; javac $J -nowarn -cp "dev/cls:$CPS" -d g9/h/dev "$HERE/InCheck.java" 2> /dev/null
    java $J -cp "g9/h/dev:dev/cls:$CPS" InCheck g9/pool.fen g9/pool.check 2> /dev/null
    paste g9/pool.tsv g9/pool.check | awk -F'\t' 'BEGIN{OFS="\t"} $4==0 {print $1,$2,int($3/100)}' | head -60000 > g9/independent.tsv
    cut -f1 g9/independent.tsv > g9/independent.fen
    tail -n +2 labels.tsv | cut -f1 > g9/screening.fen
    tail -n +2 labels.tsv | awk -F'\t' 'BEGIN{OFS="\t"}{s=($1 ~ / w /)?1:-1; c=$3; if($4!="") c=($4>0)?3200:-3200; print $1,c*s}' | paste - out/games.txt > g9/screening.tsv
    wc -l g9/independent.tsv g9/screening.tsv g9/mates.tsv; sha256sum g9/independent.tsv g9/screening.tsv g9/mates.tsv ;;
  mates) search mates 10 && $PY "$HERE/gates9.py" mates g9/mates.tsv g9/mates.dev.tsv g9/mates.cand.tsv ;;
  error) search independent 8 && $PY "$HERE/gates9.py" error g9/independent.tsv g9/independent.dev.tsv g9/independent.cand.tsv ;;
  screening) search screening 8 && $PY "$HERE/gates9.py" error g9/screening.tsv g9/screening.dev.tsv g9/screening.cand.tsv ;;
esac
