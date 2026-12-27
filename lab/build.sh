#!/usr/bin/env bash
# lab-jars/base.jar is develop 22735a51, pure.jar the candidate commit, cand.jar the candidate plus the lab counters.
set -euo pipefail
python3 -m pip install -q chess==1.11.2
case "$SHARD" in suite*) exit 0 ;; esac
mkdir -p lab-jars
jar_of() { find "$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*'; }
mvn -B -q -pl engine-core,engine-uci -am package -DskipTests
cp "$(jar_of .)" lab-jars/cand.jar
if [ "$SHARD" = sig ]; then
  for pair in base:22735a51 pure:d03b78c4; do
    git worktree add -q --detach "../${pair%:*}-src" "${pair#*:}"
    (cd "../${pair%:*}-src" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
    cp "$(jar_of "../${pair%:*}-src")" "lab-jars/${pair%:*}.jar"
  done
fi
sha256sum lab-jars/*.jar
nproc
