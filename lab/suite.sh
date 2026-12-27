#!/usr/bin/env bash
# The tests of the candidate commit without the lab instrumentation, then two mutants that show the new tests can fail:
# the cut removed, and the zero window guard removed. Focused tests only: the candidate was stopped at gate 0.
set -euo pipefail
CAND=8a6d852c
F=engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
git checkout -q "$CAND" -- engine-core engine-uci
git diff --stat "$CAND" -- engine-core engine-uci

run() {
  mvn -B -ntp -pl engine-core test -Dtest="$1" -Dsurefire.failIfNoSpecifiedTests=false > "lab-out/mvn-$2.txt" 2>&1 || true
  echo "TESTS $2 $(grep -E '^\[(INFO|WARNING|ERROR)\] Tests run:' "lab-out/mvn-$2.txt" | tail -1)"
  grep -E '^\[ERROR\]   |COMPILATION' "lab-out/mvn-$2.txt" | head -12 || true
}

run 'MultiCutTest,SearchSwitchesTest,SearchSwitchEffectTest,SearchSwitchExclusivityTest,SingularSearchBoundSemanticsTest' candidate

mutant() {
  git checkout -q "$CAND" -- "$F"
  sed -i "$1" "$F"
  git diff --stat "$CAND" -- "$F"
  run MultiCutTest "$2"
}
mutant 's/return singularBeta(TranspositionTable.scoreOf(ttData), effectiveDepth);/multiCuts += 0;/' nocut
mutant 's/&& beta - alpha == 1$/\&\& beta > alpha/' pvguard
