#!/usr/bin/env bash
# Late quiet pruning before its merge: parity with the key off and the screen of known mates, again on the integrated source.
# base: develop 22735a51. lq: branch head b5d3e969. Run from the worktree of the branch, under the shared host lock.
set -e
export E=../vex-nnue-work/qualification-20261228/late-quiet-merge B=../vex-nnue-work/overnight-20261226/late-quiet/bench31.fens
NET=networks/empyrean-1/empyrean-1.nnue; mkdir -p "$E/parity" "$E/tactics"
for ev in classical nnue; do
  v=classical; [ "$ev" = nnue ] && v=$NET
  echo "base base $ev $v -Dvex.nodeAccounting=false"
  echo "lq-off lq $ev $v -Dvex.off=late_quiet_static"; echo "lq-on lq $ev $v -Dvex.nodeAccounting=false"
done | xargs -P 6 -n 5 bash -c '
  python3 ../vex-nnue-work/continuation-history/sig.py "$E/$1.jar" "$3" "$B" 13 "$E/parity/$0-$2.json" -Xmx384m "$4" >/dev/null 2>"$E/parity/$0-$2.err"'
for ev in classical nnue; do for b in base lq; do for i in 0 1 2 3; do echo "$ev $i $b"; done; done; done | xargs -P 8 -n 3 bash -c '
  _JAVA_OPTIONS="-Xmx384m" uv run --offline --no-project --with chess python ../vex-nnue-work/overnight-20261226/selectivity/mates.py \
    docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py \
    "$E/$2.jar" networks/empyrean-1/empyrean-1.nnue ../vex-nnue-work/h512-heads/qualification/mates.tsv \
    "$0" "$1" 4 1000000 "$E/tactics/$2-$0-$1.jsonl" >"$E/tactics/$2-$0-$1.log" 2>&1'
python3 "$E/compare.py" "$E" | tee "$E/result.txt"
