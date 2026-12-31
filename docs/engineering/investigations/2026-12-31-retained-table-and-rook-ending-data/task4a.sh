# task4a.sh LANE : the grid of evaluator and selectivity on 300 positions, and the scores of drawn and lost positions after a search
cd "$(dirname "$0")"; . ../release-0100/env.sh; Q=-Dvex.off=late_quiet_static; T=-Ddiag.tables=$PWD/tables
k() { [ -e tt/rook/keep-$1.jsonl ] || ./run.sh $PY12 rook.py keep $1 "$2" $3 one-201.txt 300 2000000; }
if [ $1 = 1 ]; then
k g-net tt3 net; k g-net-lqs tt3:$Q net; k g-cls tt3 classical; k g-cls-lqs tt3:$Q classical
./run.sh $PY12 rook.py scores net tt3 net 2000000 150; ./run.sh $PY12 rook.py scores cls tt3 classical 2000000 150
else
k g-net25 tt3:-Ddiag.result=25,$T net; k g-net25-lqs tt3:-Ddiag.result=25,$T,$Q net
k g-net100 tt3:-Ddiag.result=100,$T net; k g-net100-lqs tt3:-Ddiag.result=100,$T,$Q net
./run.sh $PY12 rook.py alone net tt3 net 2000000 g-net; ./run.sh $PY12 rook.py alone net-lqs tt3:$Q net 2000000 g-net
fi
