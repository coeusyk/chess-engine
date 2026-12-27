#!/usr/bin/env bash
# Shards s0 to s3: the 1,050 known mates, entries to the first mate. Shards p0, p1: the two go mate positions under
# 25 move order seeds. p0 also checks that the instrumentation leaves develop's lines unchanged.
set -euo pipefail
NET=$PWD/networks/empyrean-1/empyrean-1.nnue
export NET
CAP=6000000
case "$SHARD" in
  s*)
    i=${SHARD#s}
    for spec in "base base" "t1 base -Dlab.tie=1" "nt nt" "lq lq" "t2 base -Dlab.tie=2" "ntall nt -Dlab.iirAll=true" \
                "t3 base -Dlab.tie=3" "t4 base -Dlab.tie=4" "ntt1 nt -Dlab.tie=1" "ntt2 nt -Dlab.tie=2"; do
      for ev in classical nnue; do echo "$ev $spec"; done
    done | I=$i CAP=$CAP xargs -P 4 -L 1 bash -c '
      ev=$0 label=$1 jar=$2; shift 2
      v=classical; [ "$ev" = nnue ] && v=$NET
      python3 lab/study.py screen "lab-jars/$jar.jar" "$v" "$I" 4 "$CAP" "lab-out/screen-$label-$ev-$I.tsv" "$label" "$@"
      echo "done $label $ev $(wc -l < "lab-out/screen-$label-$ev-$I.tsv") $SECONDS s"'
    ;;
  p*)
    i=${SHARD#p}
    if [ "$i" = 0 ]; then
      for ev in classical nnue; do for jar in plain base; do echo "$ev $jar"; done; done | xargs -P 4 -n 2 bash -c '
        v=classical; [ "$0" = nnue ] && v=$NET
        python3 lab/sig.py "lab-jars/$1.jar" "$v" lab/bench31.fens 13 "lab-out/sig-$0-$1.json"'
      python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    a, b = (json.load(open(f"lab-out/sig-{ev}-{j}.json")) for j in ("plain", "base"))
    print(ev, "instrumented develop identical positions", sum(x["lines"] == y["lines"] for x, y in zip(a, b)), "of", len(a))
PY
      rm lab-out/sig-*.json
    fi
    for spec in "base base" "nt nt" "lq lq" "ntall nt -Dlab.iirAll=true"; do echo "$spec"; done | I=$i xargs -P 4 -L 1 bash -c '
      label=$0 jar=$1; shift 1
      python3 lab/study.py pinned "lab-jars/$jar.jar" "$I" 2 600000000 "lab-out/pinned-$label-$I.tsv" "$label" "$@"'
    ;;
esac
