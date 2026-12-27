#!/usr/bin/env bash
# Study h1-probcut. $SHARD is a name from lab/shards.json. Results go to lab-out/.
set -euo pipefail
mkdir -p lab-out
export PYTHONPATH=lab
case "$SHARD" in
  suite)
    top=$PWD
    git worktree add -q --detach ../cand-src d03b78c4
    cd ../cand-src
    mvn -B -ntp -fae -pl engine-core,engine-uci -am test -Dmaven.test.failure.ignore=true > "$top/lab-out/mvn-test.txt" 2>&1 || echo "mvn exit $?"
    grep -E "BUILD|^\[(INFO|WARNING|ERROR)\] Tests run:" "$top/lab-out/mvn-test.txt" | tail -4
    python3 "$top/lab/failures.py" suite | tee "$top/lab-out/failures.tsv"
    ;;
  sig) python3 lab/h1.py sig ;;
  singular) python3 lab/h1.py singular ;;
  screen-*)
    sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null
    python3 lab/h1.py screen "${SHARD#screen-}" 3 ;;
  audit-*) python3 lab/h1.py audit "${SHARD#audit-}" ;;
esac
