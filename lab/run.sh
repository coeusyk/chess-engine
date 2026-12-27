#!/usr/bin/env bash
# Round 2. Shards h0 to h2: the held-out positions of held.tsv under fresh move orders. Shard h3: ply 109.
set -euo pipefail
specs() { # label jar seed [jvm]
  for s in 101 102 103 104 105 106 107 108 109; do
    echo "base base $s"; echo "baseB base $((s + 10))"; echo "nt nt $s"; echo "lq lq $s"; echo "ntall nt $s -Dlab.iirAll=true"
  done
  echo "nt nt 0"; echo "base base 0"; echo "lq lq 0"; echo "ntall nt 0 -Dlab.iirAll=true"
}
i=${SHARD#h}
if [ "$i" = 3 ]; then
  specs | xargs -P 4 -L 1 bash -c '
    label=$0 jar=$1 seed=$2; shift 2
    python3 lab/held.py ply "lab-jars/$jar.jar" "$label" "$seed" 100000000 "lab-out/held-ply-$label-$seed.tsv" "$@"' | sort -u
else
  for ev in classical nnue; do specs | sed "s/^\([^ ]* [^ ]* [^ ]*\)/$ev \1/"; done | I=$i xargs -P 4 -L 1 bash -c '
    ev=$0 label=$1 jar=$2 seed=$3; shift 3
    python3 lab/held.py set "lab-jars/$jar.jar" "$label" "$seed" "$ev" "$I" 3 30000000 "lab-out/held-$ev-$label-$seed-$I.tsv" "$@"
    echo "done $ev $label $seed $SECONDS s"'
fi
cat lab-out/held-*.tsv | wc -l
