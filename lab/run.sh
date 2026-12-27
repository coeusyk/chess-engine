#!/usr/bin/env bash
# Do the tests of #495 still fail when the mate verification never runs, on develop and with the mate distance bounds?
set -uo pipefail
LAB=$PWD/lab

run() { # tree, label
  rm -rf "../$1/engine-core/target/surefire-reports"
  (cd "../$1" && mvn -B -q -pl engine-core -am test -Dtest=UnprovenMateScoreTest -Dsurefire.failIfNoSpecifiedTests=false \
      -Dmaven.test.failure.ignore=true) > "lab-out/$2.log" 2>&1
  echo "== $2 (maven exit $?)"
  python3 "$LAB/review.py" report "../$1"
}

python3 "$LAB/review.py" probe ../src-cand
run src-dev develop-unchanged
run src-cand candidate-unchanged
grep -h '^PROBE' lab-out/candidate-unchanged.log
python3 "$LAB/review.py" mutant ../src-dev
python3 "$LAB/review.py" mutant ../src-cand
run src-dev develop-verification-never-runs
run src-cand candidate-verification-never-runs
