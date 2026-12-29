#!/bin/bash
# build.sh C22KBENCH_JAVA : compiles the untouched and the instrumented chess22k, plus the audit's driver for both
set -e
here="$(cd "$(dirname "$0")" && pwd)"
for v in orig lab; do
    rm -rf "$here/out-$v"
    mkdir -p "$here/out-$v"
    find "$here/src-$v/nl" -name '*.java' > "$here/files.txt"
    extra=""
    [ $v = lab ] && extra="$here/src-lab/LabC22k.java"
    javac -nowarn -d "$here/out-$v" @"$here/files.txt" $extra "$1" 2>&1 | grep -E 'error|\.java:[0-9]+' || true
done
rm -f "$here/files.txt"
