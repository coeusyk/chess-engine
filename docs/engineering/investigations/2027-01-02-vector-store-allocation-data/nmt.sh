#!/bin/bash
# nmt.sh: native memory by category after one depth-13 search, one run each
cd "$(dirname "$0")"; mkdir -p nmt; J=$VEX_JAVA
for a in "h512_s8_a 1" "h512_s8_a 4" "h512_s8_a 8" "empyrean-1 4"; do set -- $a
  printf 'uci\nsetoption name Threads value %s\nsetoption name StrictNnue value true\nsetoption name EvalFile value %s.nnue\nsetoption name EvalType value NNUE\nposition startpos\ngo movetime 2000\n' $2 $1 > nmt/in.txt
  (cat nmt/in.txt; sleep 4; echo quit) | "$J" --add-modules jdk.incubator.vector -XX:NativeMemoryTracking=summary -XX:+UnlockDiagnosticVMOptions -XX:+PrintNMTStatistics -jar new.jar 2>/dev/null | tr -d '\r' > nmt/$1-t$2.txt
  echo "== $1 t$2"; grep -E "^Total|^- +(Java Heap|Class|Thread|Code|GC|Compiler|Internal|Symbol|Arena|Metaspace|Shared|Native|Synchron|Module|Tracing|Logging|Safepoint)|^-" nmt/$1-t$2.txt | tr -s ' ' | head -24
done
