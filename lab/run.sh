#!/usr/bin/env bash
# Round 5: the engine test suites with the alpha-beta clip on (shard suite), with the checks arm (shard suite-checks), and the Stockfish check (shard sf).
set -euo pipefail
if [ "$SHARD" = sf ]; then
  sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null
  python3 lab/sfcheck.py | tee lab-out/sfcheck.txt
  exit 0
fi
if [ "$SHARD" = suite-checks ]; then
  sed -i 's/System.getProperty("lab.arm", "noq")/System.getProperty("lab.arm", "checks")/' engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
  grep -c 'System.getProperty("lab.arm", "checks")' engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
fi
timeout 1500 mvn -B -ntp -fae -pl engine-core,engine-uci -am test -Dmaven.test.failure.ignore=true > lab-out/mvn-test.txt 2>&1 || echo "suite exit $?"
grep -E "Tests run:|FAIL|BUILD|Tests in error|Failures:" lab-out/mvn-test.txt | grep -E "FAIL|ERROR|BUILD|^\[INFO\] Tests run:|^\[WARNING\] Tests run:" | tail -60
