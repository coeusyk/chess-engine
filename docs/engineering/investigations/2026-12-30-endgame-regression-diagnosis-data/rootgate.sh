B="-Xmx512m -XX:+UseSerialGC -XX:ActiveProcessorCount=2 --add-modules jdk.incubator.vector -Ddiag.root.gate=true"
for e in "" "--eval-type NNUE --eval-file $RUN/empyrean-1.nnue"; do echo "bench ${e:+network} $(./run.sh java $B -jar jars/diag-root.jar --bench $e 2>/dev/null | grep 'Nodes searched')"; done
export JAVA_TOOL_OPTIONS="-Ddiag.root.gate=true"
for g in "mate-kbbk classical" "mate-kbbk network" "queen-knight-pawn classical" "imbalance-saavedra network"; do ./run.sh $PY12 lab.py game $g diag-root --out games-root.jsonl; done
for n in 2000000 20000000; do echo "rook-bishop $n"; ./run.sh $PY12 lab.py search "3k4/8/3K4/3B4/8/8/1r6/4R3 b - - 0 1" diag-root --net --nodes $n | awk -v from=17 -f itertrace.awk; done
./run.sh $PY12 lab.py many kbbk diag-root --n 40 --seed 1 --least 20 --out pop-root.jsonl
./run.sh $PY12 lab.py many kqkp diag-root --n 15 --seed 1 --least 20 --out pop-root.jsonl
./run.sh $PY12 lab.py many kqkr diag-root --net --n 10 --seed 1 --least 30 --out pop-root.jsonl
