#!/usr/bin/env bash
# Jars: base (develop 7b347c2b) and cand (the fail high answer merged with it).
set -euo pipefail
mkdir -p lab-jars lab-out
build() { # name, commit
  git worktree add -q --detach "../src-$1" "$2"
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "../src-$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$1.jar"
}
build base 7b347c2b0176e1ad3cc6994d2e038d0ccc0c6359
build cand 9164b3d7
sha256sum lab-jars/*.jar | tee "lab-out/jars-$SHARD.txt"
nproc
