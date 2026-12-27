#!/usr/bin/env bash
# Round 3. Shards h0 to h2: the held-out positions of held.tsv under fresh move orders. Shard h3: the go mate positions.
set -euo pipefail
specs() { # label jar seed [jvm]
  for s in 201 202 203 204 205 206 207 208 209; do
    echo "base base $s"; echo "baseB base $((s + 10))"; echo "nt nt $s"; echo "lq lq $s"; echo "ntall nt $s -Dlab.iirAll=true"
  done
}
i=${SHARD#h}
if [ "$i" = 3 ]; then
  for pid in p1 p2; do specs | sed "s/^\([^ ]* [^ ]* [^ ]*\)/$pid \1/"; done | xargs -P 4 -L 1 bash -c '
    pid=$0 label=$1 jar=$2 seed=$3; shift 3
    python3 lab/held.py two "lab-jars/$jar.jar" "$label" "$seed" "$pid" 600000000 "lab-out/held-$pid-$label-$seed.tsv" "$@"
    echo "done $pid $label $seed $SECONDS s"'
else
  for ev in classical nnue; do specs | sed "s/^\([^ ]* [^ ]* [^ ]*\)/$ev \1/"; done | I=$i xargs -P 4 -L 1 bash -c '
    ev=$0 label=$1 jar=$2 seed=$3; shift 3
    python3 lab/held.py set "lab-jars/$jar.jar" "$label" "$seed" "$ev" "$I" 3 30000000 "lab-out/held-$ev-$label-$seed-$I.tsv" "$@"
    echo "done $ev $label $seed $SECONDS s"'
fi
cat lab-out/held-*.tsv | wc -l
