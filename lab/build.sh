#!/usr/bin/env bash
# lab-jars/base.jar, lq.jar (#588) and nt.jar (#593) carry the lab instrumentation; plain.jar is develop 63c497ad untouched.
set -euo pipefail
mkdir -p lab-jars
build() { # tree jar
  (cd "$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$2.jar"
}
git worktree add --detach ../plain-src 63c497ade3107d8174e72532dc881fc882e17378
git worktree add --detach ../base-src 63c497ade3107d8174e72532dc881fc882e17378
git worktree add --detach ../lq-src origin/feat/late-quiet-static-pruning
git worktree add --detach ../nt-src origin/feat/node-type-depth-reduction
python3 lab/patch.py ../base-src
python3 lab/patch.py ../lq-src
python3 lab/patch.py ../nt-src --gate
build ../plain-src plain
build ../base-src base
build ../lq-src lq
build ../nt-src nt
git -C ../lq-src log -1 --format='lq %H'
git -C ../nt-src log -1 --format='nt %H'
sha256sum lab-jars/*.jar
python3 -m pip install -q chess==1.11.2
nproc
