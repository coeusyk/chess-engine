#!/usr/bin/env bash
# The full engine-core and engine-uci suites of the candidate commit without the lab instrumentation, then two mutants
# that show the new tests can fail: the cut removed, and the zero window guard removed.
set -euo pipefail
CAND=8a6d852c
F=engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
git checkout -q "$CAND" -- engine-core engine-uci
git diff --stat "$CAND" -- engine-core engine-uci
mvn -B -ntp -fae -pl engine-core,engine-uci -am test -Dmaven.test.failure.ignore=true > lab-out/mvn-test.txt 2>&1 || echo "mvn exit $?"
grep -E "Tests run:|BUILD" lab-out/mvn-test.txt | grep -E "BUILD|^\[(INFO|WARNING|ERROR)\] Tests run:" | tail -4
python3 lab/failures.py | tee lab-out/failures.tsv

mutant() {
  git checkout -q "$CAND" -- "$F"
  sed -i "$1" "$F"
  git diff --stat "$CAND" -- "$F"
  mvn -B -ntp -pl engine-core test -Dtest=MultiCutTest -Dsurefire.failIfNoSpecifiedTests=false > "lab-out/mvn-$2.txt" 2>&1 || true
  echo "MUTANT $2 $(grep -E '^\[(INFO|WARNING|ERROR)\] Tests run:' "lab-out/mvn-$2.txt" | tail -1)"
  grep -E '^\[ERROR\]   ' "lab-out/mvn-$2.txt" | head -6 || true
}
mutant 's/return singularBeta(TranspositionTable.scoreOf(ttData), effectiveDepth);/multiCuts += 0;/' nocut
mutant 's/\&\& beta - alpha == 1$/\&\& beta > alpha/' pvguard
