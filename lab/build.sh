#!/usr/bin/env bash
# lab-jars/cand.jar is this branch: develop 22735a51 plus the node bound (-Dlab.mdp=true) and an entry count.
# lab-jars/<arm>.jar is the same with lab/ports/<arm>.patch. Only the patched files are recompiled.
set -euo pipefail
python3 -m pip install -q chess==1.11.2
case "${SHARD:-}" in suite-*|s593-*) exit 0 ;; esac
mkdir -p lab-jars
mvn -B -q -pl engine-core,engine-uci -am package -DskipTests
cp "$(find engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/cand.jar
top=$PWD
for p in lab/ports/*.patch; do
  a=$(basename "$p" .patch)
  git worktree add -q --detach "../arm-$a" HEAD
  git -C "../arm-$a" apply "$top/$p"
  mkdir -p "../cls-$a"
  (cd "../arm-$a" && javac --add-modules jdk.incubator.vector -cp "$top/lab-jars/cand.jar" -d "$top/../cls-$a" $(git diff --name-only))
  cp lab-jars/cand.jar "lab-jars/$a.jar"
  jar uf "lab-jars/$a.jar" -C "../cls-$a" .
done
if [ "${SHARD:-}" = sig ]; then
  git worktree add -q --detach ../base-src 22735a51
  (cd ../base-src && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find ../base-src/engine-uci/target -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" lab-jars/base.jar
fi
sha256sum lab-jars/*.jar
nproc
