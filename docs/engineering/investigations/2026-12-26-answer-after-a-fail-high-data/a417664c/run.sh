#!/bin/bash
# The replay of the 1,858 cuts on develop a417664c. Usage, from anywhere:
#   run.sh WORK DEVELOP_JAR CANDIDATE_JAR NETWORK SEARCHER_JAVA
# WORK is an empty folder, the jars are the two of the registration and SEARCHER_JAVA is Searcher.java of a417664c.
# Every search is a node budget cut with one thread, two searches at a time, so no result depends on the clock.
# It takes about 25 minutes on four shared cores. logger.patch applies to Searcher.java of a417664c only.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
data=$(dirname "$here")
work=$(mkdir -p "$1" && cd "$1" && pwd)
base=$(realpath "$2") cand=$(realpath "$3") net=$(realpath "$4") searcher=$(realpath "$5")
mkdir -p "$work"/{classes,logger,out,cases}
(cd "$data" && python3 -I merged/replay_merged.py prepare "$work")
split -n l/6 -d "$work/cuts.in" "$work/part-"
javac -d "$work/classes" -cp "$cand" "$here/Replay591.java"

replay() { # name jar clock variant [jvm args]
  local name=$1 jar=$2 clock=$3 variant=$4; shift 4
  for part in "$work"/part-*; do
    java --add-modules jdk.incubator.vector -Xmx2g "$@" -cp "$jar:$work/classes" Replay591 \
      "$part" "$net" 2 "$work/out/$name-${part##*-}.tsv" "$clock" "$variant" > "$work/out/$name.log" 2>&1 \
      || { tail -20 "$work/out/$name.log"; return 1; }
  done
  cat "$work/out/$name"-[0-9][0-9].tsv > "$work/out/out-$name.tsv"
}
replay base "$base" noclock plain
replay off "$cand" clock plain -Dvex.failhighanswer=off
replay on "$cand" clock plain
replay noclock "$cand" noclock plain
replay base-multipv "$base" noclock multipv
replay on-multipv "$cand" clock multipv
replay base-searchmoves "$base" noclock searchmoves
replay on-searchmoves "$cand" clock searchmoves
python3 -I "$here/compare.py" "$work/out" "$data" | tee "$work/compare.out"

# A copy of develop with a root logger says, without the rule, what the rule should answer at each cut.
cp "$searcher" "$work/logger/Searcher.java"
patch -s "$work/logger/Searcher.java" "$here/logger.patch"
javac -d "$work/logger" -cp "$base" "$work/logger/Searcher.java" "$here/Cases.java"
for part in "$work"/part-*; do
  java --add-modules jdk.incubator.vector -Xmx2g -cp "$work/logger:$base" Cases \
    "$part" "$net" 2 "$work/cases/cases-${part##*-}.tsv" > "$work/cases/log.txt" 2>&1 || { tail -20 "$work/cases/log.txt"; exit 1; }
done
python3 -I "$here/check.py" "$work/out" "$work/cases" | tee "$work/check.out"
python3 -I "$here/table.py" "$work/out" "$work/cases" "$work/replay-a417664c.tsv" | tee "$work/table.out"
