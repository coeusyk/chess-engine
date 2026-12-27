#!/usr/bin/env bash
# lab-jars/base.jar is develop 22735a51. The analysis shard needs no engine.
set -euo pipefail
python3 -m pip install -q chess==1.11.2 numpy
nproc
[ "$SHARD" = analyse ] && exit 0
mkdir -p lab-jars
git worktree add --detach ../base-src 22735a51
(cd ../base-src && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
cp "$(find ../base-src/engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/base.jar
sha256sum lab-jars/base.jar
sudo apt-get update -qq && sudo apt-get install -y -qq stockfish >/dev/null
