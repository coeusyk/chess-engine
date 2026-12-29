#!/usr/bin/env bash
# run.sh CLASS args...
W=@WORK@/work/c4
CP=$W/classes:@WORK@/wt/c4/engine-core/target/classes:@SHARED@/jars/develop-7b347c2b.jar
exec @SHARED@/bin/heavy java --add-modules jdk.incubator.vector -Xmx1500m -XX:+UseSerialGC -cp $CP $JOPTS "$@" 2> >(grep -v "Picked up\|WARNING: Using incubator" >&2)
