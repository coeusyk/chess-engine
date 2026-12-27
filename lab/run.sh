#!/usr/bin/env bash
# Round 4: the engine test suites with the alpha-beta clip on (shard suite), and the Stockfish check (shard sf).
set -euo pipefail
if [ "$SHARD" = sf ]; then
  sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null
  python3 lab/sfcheck.py | tee lab-out/sfcheck.txt
  exit 0
fi
timeout 1500 mvn -B -ntp -fae -pl engine-core,engine-uci -am test -Dmaven.test.failure.ignore=true > lab-out/mvn-test.txt 2>&1 || echo "suite exit $?"
grep -E "Tests run:|FAIL|BUILD|Tests in error|Failures:" lab-out/mvn-test.txt | grep -E "FAIL|ERROR|BUILD|^\[INFO\] Tests run:|^\[WARNING\] Tests run:" | tail -60
