#!/bin/sh
# Run from the worktree root, after the jar is built:  flock -s ../vex-host.lock sh <this file> log|judge-samples|judge-flips
set -eu
E=$(dirname "$0")
R=$E/raw
M=coeusyk.game.chess.core.search.CorrProbe
NET=networks/empyrean-1/empyrean-1.nnue
JAR=$(ls engine-uci/target/engine-uci-*.jar | grep -v /original- | head -n 1)
run() { timeout 600 java -Xmx512m --add-modules jdk.incubator.vector "$@"; }
mkdir -p "$R"

pids=""
case $1 in
log)
    run -cp "$JAR" $M log "$E/positions.tsv" "$R/classical-P" 200000 & pids="$pids $!"
    run -Dvex.off=corr_hist -cp "$JAR" $M log "$E/positions.tsv" "$R/classical-N" 200000 & pids="$pids $!"
    run -cp "$JAR" $M log "$E/positions.tsv" "$R/empyrean-P" 200000 $NET & pids="$pids $!"
    run -Dvex.off=corr_hist -cp "$JAR" $M log "$E/positions.tsv" "$R/empyrean-N" 200000 $NET & pids="$pids $!"
    ;;
judge-samples|judge-flips)
    if [ "$1" = judge-samples ]; then kind=samples; stems="classical-P classical-N empyrean-P empyrean-N"
    else kind=flips; stems="classical-P empyrean-P"; fi
    for stem in $stems; do
        net=""
        case $stem in empyrean*) net=$NET ;; esac
        run -Dvex.off=corr_hist -cp "$JAR" $M judge "$R/$stem.$kind.tsv" "$R/$stem.$kind.judged.tsv" 30000 $net & pids="$pids $!"
    done
    ;;
esac
for p in $pids; do wait "$p"; done
