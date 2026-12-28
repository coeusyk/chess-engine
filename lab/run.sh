#!/usr/bin/env bash
# Shards 0 to 4 each take every fifth position of both sets and run the three builds on it with both evaluators.
# parity: 71 positions to a fixed depth, develop against the key off and on. mutants, interrupt: the planted faults.
set -euo pipefail
data=docs/engineering/investigations/2026-12-28-mate-distance-bounds-data/a417664c
case $SHARD in
recapture)
  data=docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data
  net=$PWD/networks/empyrean-1/empyrean-1.nnue
  python3 lab/wide.py input > wide.in
  split -n r/4 -d wide.in wide-part-
  mkdir -p logger
  cp ../src-base/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java logger/Searcher.java
  patch -s logger/Searcher.java "$data/a417664c/logger.patch"
  javac -d logger -cp lab-jars/base.jar logger/Searcher.java "$data/a417664c/Cases.java"
  for p in wide-part-0?; do
    java --add-modules jdk.incubator.vector -Xmx2g -cp logger:lab-jars/base.jar Cases "$p" "$net" 1 "lab-out/$p.tsv" > "$p.log" 2>&1 &
  done
  wait
  wc -l wide.in lab-out/wide-part-*
  python3 lab/wide.py keep lab-out/wide-part-*.tsv > lab-out/kept.tsv
  rm lab-out/wide-part-*.tsv
  cut -f1 lab-out/kept.tsv | sort | uniq -c
  exit 0 ;;
suites)
  python3 docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data/ea35fde3/mutants.py lab-out/failhigh-mutants.txt
  git status --short | head -5
  mvn -B clean test > lab-out/suites.log 2>&1 || echo "maven exit $?" >> lab-out/suites.log
  grep -E '^\[(INFO|WARNING|ERROR)\] Tests run:.*[0-9]$|BUILD|maven exit' lab-out/suites.log | tee lab-out/suites.txt
  exit 0 ;;
mutants)
  python3 "$data/mutants.py" lab-out/mutants.txt
  exit 0 ;;
interrupt)
  sed 's/^DEVELOP = .*/DEVELOP = "c709b431d90c3e70bbc66c127e9865a0985cb151"/' "$data/interrupt_mutants.py" > lab/interrupt_mutants.py
  python3 lab/interrupt_mutants.py lab-out/interrupt_mutants.txt
  exit 0 ;;
esac
if [[ $SHARD == moves ]]; then # the checker of #613, reported beside the registered screens
  step1=docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py
  net=$PWD/networks/empyrean-1/empyrean-1.nnue
  for jar in base both; do
    for ev in classical nnue; do
      python3 lab/mates.py "$step1" "lab-jars/$jar.jar" "$net" lab/mates.tsv "$ev" 0 1 1000000 "lab-out/moves-$jar-$ev.jsonl" &
    done
  done
  wait
  for jar in base both; do cat "lab-out/moves-$jar-classical.jsonl" "lab-out/moves-$jar-nnue.jsonl" > "lab-out/moves-$jar.jsonl"; done
  wc -l lab-out/moves-*.jsonl
  code=0
  python3 tools/mate_moves.py lab-out/moves-base.jsonl lab-out/moves-both.jsonl --reference-jar lab-jars/base.jar --candidate-jar lab-jars/both.jar \
    --judge /usr/games/stockfish --cache lab-out/verdicts.jsonl > lab-out/mate_moves.txt || code=$?
  echo "exit status $code" | tee -a lab-out/mate_moves.txt
  exit 0
fi
python3 - <<'PY' > jobs.txt
import json, os
shard = os.environ["SHARD"]
if shard == "parity":
    s, n = 0, 1
    jobs = [("parity", a, ev) for ev in ("classical", "nnue") for a in ("base", "off", "on", "base-i", "both-i")]
else:
    s, n = int(shard), 5
    jobs = [(mode, a, ev) for ev in ("classical", "nnue") for mode in ("screen", "heldout")
            for a in ("base-i", "node-i", "both-i")]
for mode, arm, ev in jobs:
    name = f"{mode}.{arm}.{ev}.{s}"
    json.dump({"mode": mode, "arm": arm, "eval": ev, "k": s, "n": n}, open(f"lab-out/job-{name}.json", "w"))
    print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'timeout 5000 python3 lab/measure.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
if [[ $SHARD == parity ]]; then
  ln -s lab-out out
  python3 "$data/parity_report.py" | tee lab-out/parity.txt
  for jar in base both; do
    java --add-modules jdk.incubator.vector -jar "lab-jars/$jar.jar" --bench 13 | grep -i 'nodes' | tail -1 | tee -a lab-out/parity.txt
  done
else
  python3 lab/shorter.py lab-out
fi
