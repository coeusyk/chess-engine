#!/usr/bin/env bash
# Jars: base-i (develop), both-i (the two bounds on develop), node-i (the same code with the move bound cut out).
# All three print the counts of lab/instrument.py, which does not change the tree.
set -euo pipefail

python3 -m pip install -q chess==1.11.2
sudo apt-get update -qq && sudo apt-get install -y -qq stockfish >/dev/null
mkdir -p lab-jars lab-out

build() { # name, commit, patch
  git worktree add -q --detach "../src-$1" "$2"
  if [[ -n ${3:-} ]]; then
    python3 lab/patch.py "$3" "../src-$1/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java"
  fi
  python3 lab/instrument.py "../src-$1/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java"
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "../src-$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$1.jar"
}

DEVELOP=a417664cbb9fcc1c828ae5528f7d7a8ea82a0dec
BOTH=3d0eee60d0cf36ee8fe73467d43027516fdf91b7
build base-i $DEVELOP
build node-i $BOTH nomove
build both-i $BOTH
{
  echo "develop $DEVELOP"
  echo "candidate $BOTH"
  sha256sum lab-jars/*.jar
} | tee "lab-out/jars-$SHARD.txt"
nproc
