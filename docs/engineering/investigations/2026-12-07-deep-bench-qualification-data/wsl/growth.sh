#!/usr/bin/env bash
# Node growth of the 31 bench positions with depth, on the develop jar (SHA-256 in ../MANIFEST.md, signature equal
# to v0.7.0 at depth 13). Single JVM per depth, deterministic node counts; elapsed time is WSL and indicative only.
# Run from a folder holding vex-develop.jar, ReleaseComparisonHarness.java and corpus.txt (BenchRunner.BENCH_FENS),
# under the shared build lock.
set -euo pipefail
for spec in "13 16" "14 16" "15 16" "16 16" "16 64"; do
  set -- $spec
  java --add-modules jdk.incubator.vector -cp vex-develop.jar ReleaseComparisonHarness.java corpus.txt "$1" "$2" \
    > "sig-d$1-h$2.tsv" 2> "sig-d$1-h$2.err"
  tail -1 "sig-d$1-h$2.err"
done
# The depth 16 signatures of the two open candidates (sig-d16-legality.tsv, sig-d16-see.tsv) were made the same way
# with their jars, hash 16.
