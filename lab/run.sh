#!/usr/bin/env bash
# Two checks: the compiled engine classes of the reviewed head and of the new one, which differ in comments and tests
# only, and the long game tests under each mutant of Board.
set -euo pipefail
mkdir -p lab-out

classes() { # name, commit
  git worktree add -q --detach "../src-$1" "$2"
  (cd "../src-$1" && mvn -B -q -pl engine-core,engine-uci -am compile -Dmaven.compiler.debug=false)
  (cd "../src-$1" && find engine-core/target/classes engine-uci/target/classes -name '*.class' | sort \
    | xargs sha256sum) > "lab-out/classes-$1.txt"
}
classes reviewed 72ecaf38
classes head 3a7a899f
echo "classes: $(wc -l < lab-out/classes-reviewed.txt) reviewed, $(wc -l < lab-out/classes-head.txt) head"
diff lab-out/classes-reviewed.txt lab-out/classes-head.txt && echo "compiled engine classes are identical"

python3 lab/mutants.py lab-out/mutants.txt
