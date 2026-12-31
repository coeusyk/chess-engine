#!/bin/bash
# The built jar of the alternative against the frozen primary and, outside the class, against the candidate.
cd "$(dirname "$0")"; . ../release-0100/env.sh; export PY12
P=tt3:-Ddiag.bare=true,-Ddiag.old=deeper
$PY12 contained.py alt new > tt/alt-contained.txt 2>&1
for e in "" "--eval-type NNUE --eval-file $RUN/empyrean-1.nnue"; do echo "bench ${e:+network} $(java -Xmx512m -XX:+UseSerialGC --add-modules jdk.incubator.vector -jar jars/alt.jar --bench $e 2>/dev/null | grep 'Nodes searched')"; done > tt/alt-bench.txt
