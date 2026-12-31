#!/bin/bash
# var.sh LABEL "JVM FLAGS" JAR SET SEED N LEAST [lab options]: one configuration on one set, written to tt/SET-SEED/LABEL.jsonl
l=$1 f=$2 j=$3 s=$4 seed=$5 n=$6 least=$7; shift 7
mkdir -p tt/$s-$seed; o=tt/$s-$seed/$l.jsonl; [ -e $o ] && exit 0
JAVA_TOOL_OPTIONS="$f" ./run.sh $PY12 lab.py many $s $j --seed $seed --n $n --least $least --out $o.part "$@" > /dev/null 2>> tt/errors.log && mv $o.part $o
