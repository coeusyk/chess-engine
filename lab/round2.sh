#!/usr/bin/env bash
# Round 2 shards. ply: the ply 109 and 123 searches per arm and bound. s593-<bound>: the four test files of #593 that
# differ from develop only by the added reflective parameter, so that the tests can run at all.
set -euo pipefail
T=engine-core/src/test/java/coeusyk/game/chess/core/search
case "$SHARD" in
  ply)
    python3 - <<'PY'
import pathlib, re
t = pathlib.Path("engine-core/src/test/java/coeusyk/game/chess/core/search/MateTtRepetitionRegressionTest.java").read_text()
block = re.search(r"GAME_2500_BLACK_MOVES = List\.of\((.*?)\);", t, re.S).group(1)
pathlib.Path("lab-out/moves.txt").write_text("\n".join(re.findall(r'"([a-h1-8qrbn]+)"', block)) + "\n")
PY
    mkdir -p ../ply
    javac -cp lab-jars/cand.jar -d ../ply lab/LabPly.java
    for a in dev 493 494 490 593 587 hist razor; do for b in 0 1; do echo "$a $b"; done; done | xargs -P 4 -n 2 bash -c '
      jar=$0; off=""
      case $0 in dev) jar=cand ;; razor) jar=cand; off="-Dvex.off=razoring" ;; esac
      mdp=""; if [ "$1" = 1 ]; then mdp="-Dlab.mdp=true"; fi
      timeout 3000 java --add-modules jdk.incubator.vector -Xmx2g $off $mdp -cp "../ply:lab-jars/$jar.jar" \
        coeusyk.game.chess.core.search.LabPly lab-out/moves.txt > "lab-out/ply-$0-$1.txt" 2>&1 || echo "exit $?" >> "lab-out/ply-$0-$1.txt"
      sed "s/^/$0 bound=$1 /" "lab-out/ply-$0-$1.txt"'
    ;;
  s593-*)
    bound=${SHARD#s593-}
    git apply lab/ports/593.patch
    if [ "$bound" = 1 ]; then
      sed -i 's/Boolean.getBoolean("lab.mdp")/true/' engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
    fi
    for f in SearcherPlyBoundsTest SingularSearchBoundSemanticsTest UnprovenMateScoreTest ForcedSingleCaptureTest; do
      git show "9559f3431a0f:$T/$f.java" > "$T/$f.java"
    done
    mvn -B -ntp -pl engine-core test -Dtest='SearcherPlyBoundsTest,SingularSearchBoundSemanticsTest,UnprovenMateScoreTest,ForcedSingleCaptureTest' \
      -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.test.failure.ignore=true > lab-out/mvn-s593.txt 2>&1 || echo "mvn exit $?"
    grep -E "BUILD|^\[(INFO|WARNING|ERROR)\] Tests run:" lab-out/mvn-s593.txt | tail -3
    python3 lab/failures.py "$SHARD"
    ;;
esac
