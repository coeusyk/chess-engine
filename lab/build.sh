#!/usr/bin/env bash
# lab-jars/cand.jar is this branch, lab-jars/base.jar is develop 63c497ad, the reference of every comparison.
set -euo pipefail
mkdir -p lab-jars
mvn -B -q -pl engine-core,engine-uci -am package -DskipTests
cp "$(find engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/cand.jar
git worktree add --detach ../base-src 63c497ade3107d8174e72532dc881fc882e17378
(cd ../base-src && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
cp "$(find ../base-src/engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/base.jar
for spec in nt:65d01f24bb30d8809f9ae6a71d8fd0f4d14bca16 lq:c5c2f6c0f3360856bef9e4b38b65336954fff327; do
  name=${spec%%:*}
  git worktree add --detach "../$name-src" "${spec#*:}"
  python3 lab/inject.py "../$name-src/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java"
  (cd "../$name-src" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "../$name-src/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$name.jar"
done
sha256sum lab-jars/*.jar
python3 -m pip install -q chess==1.11.2
nproc
