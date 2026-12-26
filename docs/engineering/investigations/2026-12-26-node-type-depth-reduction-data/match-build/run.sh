#!/usr/bin/env bash
# Both candidates again after develop took #592 (63c497ad). Run from the node type worktree under the shared host lock.
# base: develop 63c497ad. lq: late quiet pruning on it. iir: node type reduction on it. 31 bench positions at depth 13 with the keys on
# and off, then the 1,070 screen positions at 1,000,000 nodes, both evaluators. At most four engines at once.
set -e
export E=../vex-nnue-work/qualification-20261226/requal B=../vex-nnue-work/overnight-20261226/late-quiet/bench31.fens
NET=networks/empyrean-1/empyrean-1.nnue; mkdir -p "$E/parity" "$E/tactics"
for ev in classical nnue; do
  v=classical; [ "$ev" = nnue ] && v=$NET
  echo "base base $ev $v -Dvex.nodeAccounting=false"
  echo "lq-off lq $ev $v -Dvex.off=late_quiet_static"; echo "lq-on lq $ev $v -Dvex.nodeAccounting=false"
  echo "iir-off iir $ev $v -Dvex.off=iir"; echo "iir-on iir $ev $v -Dvex.nodeAccounting=false"
done | xargs -P 4 -n 5 bash -c '
  python3 ../vex-nnue-work/continuation-history/sig.py "$E/$1.jar" "$3" "$B" 13 "$E/parity/$0-$2.json" -Xmx384m "$4" >/dev/null 2>"$E/parity/$0-$2.err"'
for ev in classical nnue; do for b in base lq iir; do for i in 0 1 2 3; do echo "$ev $i $b"; done; done; done | xargs -P 4 -n 3 bash -c '
  _JAVA_OPTIONS="-Xmx384m" uv run --offline --no-project --with chess python ../vex-nnue-work/overnight-20261226/selectivity/mates.py \
    docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py \
    "$E/$2.jar" networks/empyrean-1/empyrean-1.nnue ../vex-nnue-work/h512-heads/qualification/mates.tsv \
    "$0" "$1" 4 1000000 "$E/tactics/$2-$0-$1.jsonl" >"$E/tactics/$2-$0-$1.log" 2>&1'
python3 "$E/compare.py" "$E"
