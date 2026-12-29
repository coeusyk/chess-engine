#!/bin/bash
# build.sh TREE OUT : compiles engine-core and engine-uci sources of TREE plus the lab classes into OUT.
# Tests are not built: this is a throwaway instrumented copy. The jars on the class path are the ones Maven resolved.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
tree="$here/$1"
out="$here/$2"
rm -rf "$out"
mkdir -p "$out"
cp "$here"/lab/*.java "$tree/engine-core/src/main/java/coeusyk/game/chess/core/search/"
cp -r "$tree"/engine-core/src/main/resources/. "$out"/ 2>/dev/null || true
cp -r "$tree"/engine-uci/src/main/resources/. "$out"/ 2>/dev/null || true
libs="$(find "$HOME/.m2/repository/org/slf4j" "$HOME/.m2/repository/ch/qos/logback" "$HOME/.m2/repository/com/fasterxml" \
        "$HOME/.m2/repository/com/google/code/gson" -name '*.jar' 2>/dev/null | tr '\n' ':')"
echo "$libs" > "$here/libs.txt"
find "$tree/engine-core/src/main/java" "$tree/engine-uci/src/main/java" -name '*.java' > "$here/files.txt"
javac -nowarn --add-modules jdk.incubator.vector -cp "$libs" -d "$out" @"$here/files.txt" 2>&1 | grep -v -i 'incubat\|^1 warning' || true
rm -f "$here/files.txt" "$here/libs.txt"
ls "$out"
