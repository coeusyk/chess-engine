#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Results go to lab-out/.
# Study: qualification of the clock only fail high answer (#591). base.jar is develop, cand.jar is the feature.
set -euo pipefail
NET=$PWD/networks/empyrean-1/empyrean-1.nnue
export NET
DATA=docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data
sha256sum lab-jars/*.jar

case "$SHARD" in
prepare)
  pwsh -NoProfile -File lab/prepare591.ps1 2>&1 | tee lab-out/prepare.txt
  ;;
mutants)
  # Each fault is put into the sources of this runner only. The named test class has to fail on it.
  S=engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
  U=engine-uci/src/main/java/coeusyk/game/chess/uci/UciApplication.java
  survived=0
  mutant() { # name file sed-expression module test-class
    sed -i "$3" "$2"
    if git diff --quiet -- "$2"; then echo "$1: NOT APPLIED"; survived=1; return 0; fi
    git diff -- "$2" | grep '^[-+] '
    if mvn -B -q -pl "$4" -am -Dtest="$5" -Dsurefire.failIfNoSpecifiedTests=false test > "lab-out/mutant-$1.txt" 2>&1; then
      echo "$1: SURVIVED"; survived=1
    else
      echo "$1: the class fails"; grep -E '^\[ERROR\]   [A-Za-z]|Tests run: [0-9]+, Fail' "lab-out/mutant-$1.txt" | tail -6
    fi
    git checkout -q -- "$2"
  }
  mutant overload "$S" 's/return timedDeepening(board, maxDepth, timeManager::shouldStopSoft/return iterativeDeepening(board, maxDepth, timeManager::shouldStopSoft/' engine-core FailHighAnswerTest
  mutant tablebase "$S" 's/Math.abs(failHigh.bestScore) >= TB_WIN_SCORE/Math.abs(failHigh.bestScore) >= MATE_SCORE - MAX_PLY/' engine-core FailHighAnswerTest
  mutant line "$S" 's/failHigh.principalVariation, true, false, true)/List.of(failHigh.bestMove), true, false, true)/' engine-core FailHighAnswerTest
  mutant multipv "$U" 's/if (info.lowerBound()) {/if (info.lowerBound() \&\& !showMultiPv) {/' engine-uci UciInfoLineTest
  exit $survived
  ;;
mutant)
  # Run on a throwaway commit that mis-wires Searcher.clockExpired: the test class has to fail.
  git log -1 --format='mutant commit %H %s'
  grep -n 'clockExpired = ' engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
  mvn -B -q -pl engine-core -Dtest=FailHighAnswerTest test 2>&1 | tee lab-out/mutant.txt
  ;;
jars)
  cp lab-jars/base.jar lab-jars/cand.jar lab-out/
  git log -1 --format='built from %H' -- engine-core engine-uci pom.xml | tee lab-out/source.txt
  ;;
replay)
  (cd "$DATA" && python3 -I merged/replay_merged.py prepare "$OLDPWD/lab-out")
  mkdir -p lab-jars/classes
  javac -d lab-jars/classes -cp lab-jars/cand.jar lab/Replay591.java
  replay() { # name jar clock variant [jvm args]
    local name=$1 jar=$2 clock=$3 variant=$4; shift 4
    java --add-modules jdk.incubator.vector -Xmx3g "$@" -cp "lab-jars/$jar.jar:lab-jars/classes" Replay591 \
      lab-out/cuts.in "$NET" 4 "lab-out/out-$name.tsv" "$clock" "$variant" > "lab-out/log-$name.txt" 2>&1 \
      || { tail -20 "lab-out/log-$name.txt"; return 1; }
    echo "done $name $SECONDS s"
  }
  replay base base noclock plain
  replay off cand clock plain -Dvex.failhighanswer=off
  replay on cand clock plain
  replay noclock cand noclock plain
  replay base-multipv base noclock multipv
  replay on-multipv cand clock multipv
  replay base-searchmoves base noclock searchmoves
  replay on-searchmoves cand clock searchmoves
  python3 -I lab/compare591.py lab-out | tee lab-out/compare.txt
  ;;
sig)
  cp lab-jars/base.jar lab-jars/cand.jar lab-out/
  for ev in classical nnue; do for arm in base cand off movetime; do echo "$ev $arm"; done; done |
    xargs -P 4 -n 2 bash -c '
      v=classical; [ "$0" = nnue ] && v=$NET
      jar=cand; [ "$1" = base ] && jar=base
      jvm=(); [ "$1" = off ] && jvm=(-Dvex.failhighanswer=off)
      # With a clock, go depth alone is ignored (maxDepth 64), so a node limit that is never reached keeps depth 13.
      depth=13; [ "$1" = movetime ] && depth="13 nodes 1000000000 movetime 3600000"
      python3 lab/sig.py "lab-jars/$jar.jar" "$v" lab/bench31.fens "$depth" "lab-out/sig-$0-$1.json" "${jvm[@]}"'
  python3 - <<'PY' | tee lab-out/sig-compare.txt
import json
for ev in ("classical", "nnue"):
    base = json.load(open(f"lab-out/sig-{ev}-base.json"))
    for arm in ("cand", "off", "movetime"):
        other = json.load(open(f"lab-out/sig-{ev}-{arm}.json"))
        same = sum(x["lines"] == y["lines"] for x, y in zip(base, other))
        print(ev, arm, "identical positions", same, "of", len(base), len(other),
              "lines", sum(len(x["lines"]) for x in base), "nodes", sum(x["nodes"] for x in base), sum(y["nodes"] for y in other))
PY
  echo "seed 20261241 in any remote ref:"
  git grep -l 20261241 $(git for-each-ref --format='%(refname)' refs/remotes) -- . ':!lab' | tee lab-out/seed.txt || true
  ;;
behaviour)
  sudo apt-get install -y -qq stockfish >/dev/null 2>&1 || { sudo apt-get update -qq >/dev/null && sudo apt-get install -y -qq stockfish >/dev/null; }
  (cd "$DATA" && python3 -I merged/replay_merged.py prepare "$OLDPWD/lab-out")
  for threads in 1 4; do
    python3 -I lab/behaviour591.py "$DATA/merged/behaviour_check.py" lab-jars/cand.jar "$NET" lab-out/cuts.in \
      /usr/games/stockfish 40 "lab-out/behaviour-$threads.jsonl" "$threads" | tee "lab-out/behaviour-$threads.txt"
  done
  ;;
esac
