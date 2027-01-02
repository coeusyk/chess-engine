#!/bin/bash
# bench.sh ROUNDS: fixed-depth time of the kernel variants, one thread, order rotated. Lines: round network variant nodes ms
cd "$(dirname "$0")"; J=$VEX_JAVA; V=(${2:-same exact full}); O=${3:-bench.txt}
for r in $(seq 1 "$1"); do for net in h512_s8_a empyrean-1; do for i in ${!V[@]}; do
  v=${V[$(((i + r) % ${#V[@]}))]}
  out=$("$J" --add-modules jdk.incubator.vector -cp "var-$v.jar;new.jar" coeusyk.game.chess.uci.UciApplication --bench-raw 13 --eval-type NNUE --eval-file $net.nnue 2>/dev/null | tr -d '\r')
  echo "$r $net $v $(sed -n 's/^Nodes searched: //p' <<< "$out") $(sed -n 's/^Time  : \([0-9]*\) ms/\1/p' <<< "$out")" | tee -a $O
done; done; done
