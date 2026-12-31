#!/bin/bash
# After the held-out games: containment of the two rules, then the discriminating part of task 4 in two lanes.
cd "$(dirname "$0")"; . ../release-0100/env.sh; export PY12
P=tt3:-Ddiag.bare=true,-Ddiag.old=deeper
(./run.sh $PY12 contained.py $P new > tt/contained-primary.txt 2>&1; ./run.sh $PY12 contained.py $P,-Ddiag.fix=true fix > tt/contained-variant.txt 2>&1
 B="-Xmx512m -XX:+UseSerialGC --add-modules jdk.incubator.vector"
 for e in "" "--eval-type NNUE --eval-file $RUN/empyrean-1.nnue"; do echo "bench ${e:+network} $(./run.sh java $B -Ddiag.bare=true -Ddiag.old=deeper -jar jars/tt3.jar --bench $e 2>/dev/null | grep 'Nodes searched')"; done > tt/bench-primary.txt; ./task4a.sh 1) &
(while pgrep -f "bash ./task3.sh 2" > /dev/null && [ $(date +%H%M) -lt 2107 ]; do sleep 5; done; ./task4a.sh 2) & wait
echo "$(date -u +%FT%TZ) task 4a done" >> tt/clock.log
