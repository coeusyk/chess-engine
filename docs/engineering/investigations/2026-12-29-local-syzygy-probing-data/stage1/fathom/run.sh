#!/bin/sh
# Fathom (C, commit c9c6fef0) against the classes of the packaged engine, joined by a pipe.
#   sh run.sh FATHOM_SRC ENGINE_JAR FIXTURES OFFICIAL_TABLES
# FATHOM_SRC is the folder with tbprobe.c, FIXTURES engine-core/src/test/resources/syzygy, OFFICIAL_TABLES the files of ../tables.sha256.
set -e
here=$(cd "$(dirname "$0")" && pwd); work=$(mktemp -d)
gcc -O2 -std=gnu11 -w -I "$1" "$here/cdriver.c" -o "$work/cdriver" -lpthread
javac -cp "$2" -d "$work/classes" "$here/Diff.java"
for run in "three $3" "ep $3" "preep $3" "rim $3" "random $4"; do
  set -- "$1" "$2" "$3" "$4" $run; echo "== set $5"
  "$work/cdriver" gen "$6" "$5" | java --add-modules jdk.incubator.vector -XX:+UseSerialGC -Xmx1g -cp "$work/classes:$2" coeusyk.game.chess.core.syzygy.Diff "$6"
done
