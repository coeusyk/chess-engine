#!/usr/bin/env bash
# Study conthist-requal. Jars in lab-jars/, all from clean detached trees:
#   base develop 22735a51, cand the merge of develop into continuation history (4da982fe),
#   basecount and candcount the same with an entry count, diag the candidate with the context check.
set -euo pipefail
BASE=22735a512d37e57734a84bc5164d708c52c4cc86
CAND=4da982fe
python3 -m pip install -q chess==1.11.2
mkdir -p lab-jars
top=$PWD
build() { # NAME COMMIT [MODE]
  git worktree add -q --detach "../src-$1" "$2"
  [ -z "${3:-}" ] || python3 "$top/lab/instrument.py" "../src-$1" "$3"
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am package -DskipTests)
  cp "$(find "../src-$1/engine-uci/target" -maxdepth 1 -name 'engine-uci-*.jar' ! -name 'original-*')" "lab-jars/$1.jar"
}
case "$SHARD" in
  sig) build base $BASE; build cand $CAND; build basecount $BASE count; build candcount $CAND count; build diag $CAND diag ;;
  depth) build basecount $BASE count; build candcount $CAND count ;;
  ctx-*) build diag $CAND diag ;;
  screen-*) build base $BASE; build cand $CAND ;;
esac
sha256sum lab-jars/*.jar
nproc
