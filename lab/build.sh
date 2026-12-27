#!/usr/bin/env bash
# lab-jars/cand.jar is this branch, lab-jars/base.jar is develop 22735a51, the reference of every comparison.
set -euo pipefail
mkdir -p lab-jars
mvn -B -q -pl engine-core,engine-uci -am package -DskipTests
cp "$(find engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/cand.jar
git worktree add --detach ../base-src 22735a512d37e57734a84bc5164d708c52c4cc86
(cd ../base-src && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
cp "$(find ../base-src/engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/base.jar
sha256sum lab-jars/*.jar
python3 -m pip install -q chess==1.11.2
nproc
