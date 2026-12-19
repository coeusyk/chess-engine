#!/usr/bin/env bash
# Node attribution for every position: the network's traced iterations against Classical's.
# Unzip traces.zip in this folder first. PY is a Python with python-chess (default python3).
cd "$(dirname "$0")"
PY=${PY:-python3}
while IFS="|" read -r id fen nnue_iters classical_iters; do
  echo "=== mates-$id network"
  $PY -I attribute.py "tr-$id.err" "$fen" 3 $nnue_iters
  echo "=== mates-$id Classical"
  $PY -I attribute.py "tr-$id-classical.err" "$fen" 3 $classical_iters
done <<'EOF'
438|k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1|3 4 5 6 7 8|3 4
443|7Q/P3k3/7p/6p1/2P5/4B3/1P3PPP/2K5 w - - 0 1|3 4 5 6|3 4
704|3k4/R7/7p/2B3p1/1P6/1B2K3/P1P3PP/8 w - - 0 1|4 5 6 7 8 9|4 5
60|8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1|4 5 6 7 8 9 10 11 12|4 5
EOF
