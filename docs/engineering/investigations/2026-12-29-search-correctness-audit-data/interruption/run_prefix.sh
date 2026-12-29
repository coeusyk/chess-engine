#!/bin/bash
cd @WORK@/work/c3
SLF=~/.m2/repository/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
@SHARED@/bin/heavy java --add-modules jdk.incubator.vector -Xmx1g -cp ${PCP:-instr-classes}:$SLF coeusyk.game.chess.core.search.PrefixHarness "$@" > ${PLOG:-prefix_$(echo "$@" | tr ' ,' '__').log} 2>&1
