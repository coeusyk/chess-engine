#!/usr/bin/env bash
# usage: run_diff.sh python|fathom FILE...   Compares the Java prober with the reference values in the files.
W=@WORK@/work/a-impl
CORE=@WORK@/wt/a/engine-core/target/classes
SLF=$(find ~/.m2/repository/org/slf4j/slf4j-api -name 'slf4j-api-*.jar' | grep -v sources | head -1)
mode=$1; shift
@SHARED@/bin/heavy java -cp $W/classes:$CORE:$SLF Diff $mode @SHARED@/tb/men34:$W/tb/men5 "$@"
