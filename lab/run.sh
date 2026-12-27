#!/usr/bin/env bash
# Two questions about the growing history of Board.
# 1. Does the fix keep the position keys across a growth inside one reversible stretch (ReviewProbeTest)?
# 2. Do the long game tests notice a growth that drops the keys (same tests on a mutated Board)?
set -uo pipefail
mkdir -p lab-out
B=engine-core/src/main/java/coeusyk/game/chess/core/models/Board.java
run() {
  mvn -B -pl engine-core,engine-uci -am test -Dtest='BoardLongGameTest,UciLongGameTest,ReviewProbeTest' \
    -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.test.failure.ignore=true 2>&1 \
    | grep -E 'Tests run:|ReviewProbeTest\.|LongGameTest\.|BUILD|COMPILATION'
}
echo "=== fix"
run | tee lab-out/fix.txt
sed -i 's/zobristStack = Arrays.copyOf(zobristStack, grown);/zobristStack = new long[grown];/' "$B"
grep -n 'zobristStack = new long\[grown\]' "$B" || exit 1
echo "=== mutant: growth drops the position keys"
run | tee lab-out/mutant.txt
