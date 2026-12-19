#!/usr/bin/env bash
# Root-level summary of the traces: the mating root moves of each position (python-chess) and how the search scored
# the mating move at each iteration and pass, for the network and for Classical.
# Unzip traces.zip in this folder first. PY is a Python with python-chess (default python3).
cd "$(dirname "$0")"
PY=${PY:-python3}
while IFS="|" read -r id fen mv; do
  echo "=== mates-$id root mate-in-3 moves: $($PY -I mate_moves.py "$fen" - 3)"
  echo "## network, root lines for $mv:"
  grep "^R " "tr-$id.err" | grep "move=$mv " | sed -E 's/ consumed=.*//'
  echo "## Classical, root lines for $mv:"
  grep "^R " "tr-$id-classical.err" | grep "move=$mv " | sed -E 's/ consumed=.*//'
done <<'EOF'
438|k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1|e8c6
443|7Q/P3k3/7p/6p1/2P5/4B3/1P3PPP/2K5 w - - 0 1|a7a8q
704|3k4/R7/7p/2B3p1/1P6/1B2K3/P1P3PP/8 w - - 0 1|c5d6
60|8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1|c3c4
EOF
