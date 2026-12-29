#!/bin/bash
cd @WORK@/work/c3
SLF=~/.m2/repository/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
CP=harness-classes:@WORK@/wt/c3/engine-core/target/classes:$SLF
NNUEOPT="--add-modules jdk.incubator.vector"
@SHARED@/bin/heavy java $NNUEOPT -Xmx1g -cp $CP coeusyk.game.chess.core.search.CutHarness "$@" > cuts_$(echo "$@" | tr ' ,' '__').log 2>&1
