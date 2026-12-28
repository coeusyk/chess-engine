#!/usr/bin/env bash
# Jars: base-i (develop), both-i (the two bounds on develop), node-i (the same code with the move bound cut out).
# These three print the counts of lab/instrument.py, which does not change the tree. The parity shard also builds both plain.
set -euo pipefail

python3 -m pip install -q chess==1.11.2
sudo apt-get update -qq && sudo apt-get install -y -qq stockfish >/dev/null
mkdir -p lab-jars lab-out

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

DEVELOP=c709b431d90c3e70bbc66c127e9865a0985cb151 # the engine sources of develop once #609 is merged
BOTH=c1018feb5cf73a15e6ee7d25bd19c1c8ad6536f0
case $SHARD in
  suites) ;;
  mutants | interrupt) # they build what they test
    mvn -B -q -pl engine-core,engine-uci -am test -Dtest=SearchSwitchesTest -Dsurefire.failIfNoSpecifiedTests=false ;;
  recapture) # the bounds on develop, without the fail high answer
    build base bf8670ff plain ;;
  moves)
    build base $DEVELOP plain
    build both $BOTH plain
    sha256sum lab-jars/*.jar | tee lab-out/moves-jars.log ;;
  *)
    build base-i $DEVELOP counts
    build both-i $BOTH counts
    if [[ $SHARD == parity ]]; then
      build base $DEVELOP plain
      build both $BOTH plain
    else
      build node-i $BOTH counts nomove
    fi
    {
      echo "develop $DEVELOP"
      echo "candidate $(git rev-parse $BOTH)"
      sha256sum lab-jars/*.jar
    } | tee "lab-out/$([[ $SHARD == parity ]] && echo parity-jars.log || echo "jars-$SHARD.txt")" ;;
esac
nproc
