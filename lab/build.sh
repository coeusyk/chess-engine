#!/usr/bin/env bash
# Jars: base (the head of #608, whose engine code is develop's once #608 is merged) and cand (the fail high answer merged with it).
set -euo pipefail
mkdir -p lab-jars lab-out
build() { # name, commit
  git worktree add -q --detach "../src-$1" "$2"
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "../src-$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$1.jar"
}
build base 915bfbf9827eb550a2c5e521eed48f61375fe848
build cand 7f624426
sha256sum lab-jars/*.jar | tee "lab-out/jars-$SHARD.txt"
nproc
