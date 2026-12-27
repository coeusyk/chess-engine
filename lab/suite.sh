#!/usr/bin/env bash
# suite-<arm>-<bound>: the full engine-core and engine-uci suites of develop 22735a51 with the port, no expectation
# touched. Bound 1 turns the node bound on by default, so every test and every child process searches with it.
set -euo pipefail
IFS=- read -r _ arm bound <<< "$SHARD"
F=engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
T=engine-core/src/test/java/coeusyk/game/chess/core/search
case $arm in dev|razor) ;; *) git apply "lab/ports/$arm.patch" ;; esac
if [ "$arm" = razor ]; then
  sed -i 's/this.razoringEnabled = switches.on(SearchSwitches.Feature.RAZORING);/this.razoringEnabled = false;/' $F
  grep -q 'this.razoringEnabled = false;' $F
fi
if [ "$bound" = 1 ]; then
  sed -i 's/Boolean.getBoolean("lab.mdp")/true/' $F
  grep -q 'LAB_MDP = true;' $F
fi
git diff --stat
mvn -B -ntp -fae -pl engine-core,engine-uci -am test -Dmaven.test.failure.ignore=true > lab-out/mvn-test.txt 2>&1 || echo "mvn exit $?"
grep -E "Tests run:|BUILD" lab-out/mvn-test.txt | grep -E "BUILD|^\[(INFO|WARNING|ERROR)\] Tests run:" | tail -4
python3 lab/failures.py "$SHARD" | tee "lab-out/failures-$SHARD.tsv"

# The candidate's own new tests against the port: they show that the port behaves as the candidate did.
case $arm in
  493) ref=e95b15d75ae0; own=NullMoveReductionTest ;;
  494) ref=61ac650ad584; own=PvAwareLmrTest ;;
  490) ref=3cccf0120bb2; own=QuietPromotionOrderingTest ;;
  hist) ref=d228e8cbf52e; own=LmrHistoryTest ;;
  593) ref=9559f3431a0f; own=NodeTypeReductionTest ;;
  587) ref=80a3961a0731; own=InternalIterativeReductionTest ;;
  *) exit 0 ;;
esac
git show "$ref:$T/$own.java" > "$T/$own.java"
mvn -B -ntp -pl engine-core test -Dtest="$own" -Dsurefire.failIfNoSpecifiedTests=false > lab-out/mvn-own.txt 2>&1 || true
echo "OWN $SHARD $(grep -E '^\[(INFO|WARNING|ERROR)\] Tests run:' lab-out/mvn-own.txt | tail -1)"
grep -E '^\[ERROR\]' lab-out/mvn-own.txt | head -8 || true
