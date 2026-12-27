#!/usr/bin/env bash
# Jars of the final code: base (develop), both (the two bounds), node (the final code with the move bound cut out).
# base-noext and both-noext have the mating-threat leaf extension off, a diagnostic. "-i" prints the counts.
set -euo pipefail
[[ $SHARD == x ]] && exit 0

python3 -m pip install -q chess==1.11.2
sudo apt-get update -qq && sudo apt-get install -y -qq stockfish >/dev/null
mkdir -p lab-jars

build() { # name, commit, instrumented, patch
  git worktree add -q --detach "../src-$1" "$2"
  if [[ -n ${4:-} ]]; then
    python3 lab/patch.py "$4" "../src-$1/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java"
  fi
  if [[ $3 == counts ]]; then
    python3 lab/instrument.py "../src-$1/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java"
  fi
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "../src-$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$1.jar"
}

DEVELOP=22735a51
BOTH=adb33bc5
build base $DEVELOP plain
build base-i $DEVELOP counts
build node-i $BOTH counts nomove
build both $BOTH plain
build both-i $BOTH counts
build base-noext-i $DEVELOP counts noext
build both-noext-i $BOTH counts noext
sha256sum lab-jars/*.jar
nproc
