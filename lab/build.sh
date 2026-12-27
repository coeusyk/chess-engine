#!/usr/bin/env bash
# lab-jars/base.jar is develop 22735a51, lab-jars/feat.jar is the candidate commit 4c3b5a0c,
# lab-jars/cand.jar is this branch: the candidate with counters of the promotion rule.
set -euo pipefail
mkdir -p lab-jars
build() { # $1 source directory, $2 jar name
  (cd "$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$2.jar"
}
build . cand
git worktree add --detach ../base-src 22735a51
build ../base-src base
git worktree add --detach ../feat-src 4c3b5a0c
build ../feat-src feat
sha256sum lab-jars/*.jar
python3 -m pip install -q chess==1.11.2
nproc
