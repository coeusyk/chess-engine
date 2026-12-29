#!/bin/bash
# run.sh dev|090 MODE --option value ... : one Vex harness process. JOPTS adds Java options such as -Dvex.off=lmp
here="$(cd "$(dirname "$0")" && pwd)"
key="$1"
shift
libs="$(find "$HOME/.m2/repository/org/slf4j" "$HOME/.m2/repository/ch/qos/logback" -name '*.jar' 2>/dev/null | tr '\n' ':')"
mode="$1"
shift
exec java -Xmx700m --add-modules jdk.incubator.vector $JOPTS -Dvex.nodeAccounting=true -cp "$here/out-$key:$libs" \
    coeusyk.game.chess.core.search.LabHarness "$mode" --engine "vex-$key" "$@" 2> >(grep -v -i incubat >&2)
