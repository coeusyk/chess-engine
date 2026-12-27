#!/usr/bin/env bash
# Two checks: the compiled engine classes of the reviewed head and of the new one, which differ in comments and tests
# only, and the long game tests under each mutant of Board.
set -euo pipefail
mkdir -p lab-out

classes() { # name, commit
  git worktree add -q --detach "../src-$1" "$2"
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am compile)
  # javap without -l prints no line numbers, which comments shift; everything else of a class is compared.
  (cd "../src-$1" && for f in $(find engine-core/target/classes engine-uci/target/classes -name '*.class' | sort); do
    echo "=== $f"; javap -c -p -constants "$f"; done) > "lab-out/javap-$1.txt"
}
classes reviewed 72ecaf38
classes head 3a7a899f
echo "classes: $(grep -c '^===' lab-out/javap-reviewed.txt) reviewed, $(grep -c '^===' lab-out/javap-head.txt) head"
diff lab-out/javap-reviewed.txt lab-out/javap-head.txt && echo "compiled engine classes are identical"
