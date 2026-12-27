#!/usr/bin/env bash
# Does BoardLongGameTest notice a growth that drops the position keys? Run on the fix (green expected) and on a Board
# whose growth keeps no key (red expected).
set -uo pipefail
mkdir -p lab-out
B=engine-core/src/main/java/coeusyk/game/chess/core/models/Board.java
run() {
  mvn -B -pl engine-core test -Dtest=BoardLongGameTest -Dmaven.test.failure.ignore=true 2>&1 \
    | grep -E 'Tests run:|BoardLongGameTest\.|BUILD|COMPILATION'
}
echo "=== fix"
run | tee lab-out/fix.txt
sed -i 's/zobristStack = Arrays.copyOf(zobristStack, grown);/zobristStack = new long[grown];/' "$B"
grep -n 'zobristStack = new long\[grown\]' "$B" || exit 1
echo "=== mutant: growth drops the position keys"
run | tee lab-out/mutant.txt
