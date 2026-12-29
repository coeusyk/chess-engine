#!/usr/bin/env bash
# Run from the root of the late quiet worktree under the shared host lock: bash qualify.sh
# Reference (base): develop with #584 merged (engine classes of ac86b944). Candidate (lq): the merge of it into the branch.
# 1. Parity: candidate with its key off against the reference, 31 bench positions at depth 13, both evaluators.
# 2. Screen: the registered known-mate set (1,070 positions) at 1,000,000 nodes, both builds and both evaluators, fresh.
set -e
E=../vex-nnue-work/integration-20261226/588
B=../vex-nnue-work/overnight-20261226/late-quiet/bench31.fens
NET=networks/empyrean-1/empyrean-1.nnue
mkdir -p "$E/tactics"
for ev in classical nnue; do
  v=classical; if [ "$ev" = nnue ]; then v=$NET; fi
  echo "base base $ev $v -Dvex.nodeAccounting=false"
  echo "off lq $ev $v -Dvex.off=late_quiet_static"
  echo "on lq $ev $v -Dvex.nodeAccounting=false"
done | E=$E B=$B xargs -P 4 -n 5 bash -c '
  python3 ../vex-nnue-work/continuation-history/sig.py "$E/vex-$1.jar" "$3" "$B" 13 "$E/parity-$0-$2.json" -Xmx384m "$4" >/dev/null 2>"$E/parity-$0-$2.err"
'
for ev in classical nnue; do for b in base:base cand:lq; do for i in 0 1 2 3; do echo "$ev $i ${b%%:*} ${b##*:}"; done; done; done | E=$E xargs -P 4 -n 4 bash -c '
  _JAVA_OPTIONS="-Xmx384m" uv run --offline --no-project --with chess python ../vex-nnue-work/overnight-20261226/selectivity/mates.py \
    docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py \
    "$E/vex-$3.jar" networks/empyrean-1/empyrean-1.nnue ../vex-nnue-work/h512-heads/qualification/mates.tsv \
    "$0" "$1" 4 1000000 "$E/tactics/$2-$0-$1.jsonl" >"$E/tactics/$2-$0-$1.log" 2>&1
'
python3 ../vex-nnue-work/continuation-history/tactics.py "$E"
