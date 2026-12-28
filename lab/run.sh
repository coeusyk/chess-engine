#!/usr/bin/env bash
# tests: the pinned cuts as they stand. replay: the 1,858 recorded cuts. depth: the bench positions to depth 13.
# scan: the root logger on develop at many budgets of every pinned position, to find a cut that shows the same case.
set -euo pipefail
data=docs/engineering/investigations/2026-12-26-answer-after-a-fail-high-data
net=$PWD/networks/empyrean-1/empyrean-1.nnue
searcher=../src-base/engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
case $SHARD in
tests)
  mvn -B -pl engine-core,engine-uci -am test -Dtest='FailHighAnswerTest,UciInfoLineTest' \
    -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.test.failure.ignore=true | grep -E 'ERROR|Tests run|BUILD' | cut -c1-400
  mkdir -p lab-out/reports
  cp engine-core/target/surefire-reports/*.txt engine-uci/target/surefire-reports/*.txt lab-out/reports/
  ;;
replay)
  bash "$data/a417664c/run.sh" work lab-jars/base.jar lab-jars/cand.jar "$net" "$searcher"
  mkdir -p lab-out/replay
  cp work/compare.out work/check.out work/table.out work/replay-a417664c.tsv work/out/out-*.tsv lab-out/replay/
  cat work/cases/cases-*.tsv > lab-out/replay/cases.tsv
  ;;
depth)
  for ev in classical "$net"; do
    n=$([[ $ev == classical ]] && echo classical || echo nnue)
    python3 "$data/a417664c/sig.py" lab-jars/base.jar "$ev" lab/bench31.fens 13 "lab-out/sig-$n-base.json" &
    python3 "$data/a417664c/sig.py" lab-jars/cand.jar "$ev" lab/bench31.fens 13 "lab-out/sig-$n-cand.json" &
    python3 "$data/a417664c/sig.py" lab-jars/cand.jar "$ev" lab/bench31.fens 13 "lab-out/sig-$n-off.json" -Dvex.failhighanswer=off &
    python3 "$data/a417664c/sig.py" lab-jars/cand.jar "$ev" lab/bench31.fens "13 nodes 1000000000 movetime 3600000" "lab-out/sig-$n-movetime.json" &
    wait
  done
  python3 - <<'PY' | tee lab-out/sig.out
import json
for ev in ("classical", "nnue"):
    base = json.load(open(f"lab-out/sig-{ev}-base.json"))
    for arm in ("cand", "off", "movetime"):
        rows = json.load(open(f"lab-out/sig-{ev}-{arm}.json"))
        assert len(rows) == len(base) == 31
        same = sum(a["fen"] == b["fen"] and a["lines"] == b["lines"] for a, b in zip(base, rows))
        print(f"{ev:9} {arm:8} identical {same} of 31, lines {sum(len(r['lines']) for r in rows)}, nodes {sum(r['nodes'] for r in rows)}")
PY
  ;;
scan)
  python3 lab/scan.py > scan.in
  split -n l/4 -d scan.in scan-part-
  mkdir -p logger lab-out/scan
  cp "$searcher" logger/Searcher.java
  patch -s logger/Searcher.java "$data/a417664c/logger.patch"
  javac -d logger -cp lab-jars/base.jar logger/Searcher.java "$data/a417664c/Cases.java" "$data/a417664c/Depth.java"
  for p in scan-part-0?; do
    java --add-modules jdk.incubator.vector -Xmx1g -cp logger:lab-jars/base.jar Cases "$p" "$net" 1 "lab-out/scan/$p.tsv" > "$p.log" 2>&1 &
  done
  wait
  wc -l scan.in lab-out/scan/*
  ;;
mutants)
  python3 "$data/7b347c2b/mutants.py" lab-out/mutants.txt
  ;;
small)
  python3 lab/small.py > small.in
  mkdir -p logger
  cp "$searcher" logger/Searcher.java
  patch -s logger/Searcher.java "$data/a417664c/logger.patch"
  javac -d logger -cp lab-jars/base.jar logger/Searcher.java "$data/a417664c/Cases.java"
  java --add-modules jdk.incubator.vector -Xmx3g -cp logger:lab-jars/base.jar Cases small.in "$net" 4 lab-out/small.tsv > small.log 2>&1
  wc -l small.in lab-out/small.tsv
  ;;
mates)
  python3 -m pip install -q chess==1.11.2
  step1=docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py
  for jar in base cand; do
    for ev in classical nnue; do
      python3 lab/mates.py "$step1" "lab-jars/$jar.jar" "$net" lab/mates.tsv "$ev" 0 1 1000000 "lab-out/mates-$jar-$ev.jsonl" &
    done
  done
  wait
  python3 - <<'PY' | tee lab-out/mates.out
import json
for ev in ("classical", "nnue"):
    a, b = ([json.loads(l) for l in open(f"lab-out/mates-{jar}-{ev}.jsonl")] for jar in ("base", "cand"))
    keep = lambda r: {k: v for k, v in r.items() if k != "seconds"}
    differ = sorted({k for x, y in zip(a, b) for k in x if x[k] != y.get(k)})
    print(ev, "rows", len(a), len(b), "equal but for the time", sum(keep(x) == keep(y) for x, y in zip(a, b)), "fields that differ", differ)
PY
  ;;
refute)
  python3 -m pip install -q chess==1.11.2
  curl -sSfL -o sf.tar https://github.com/official-stockfish/Stockfish/releases/download/sf_18/stockfish-ubuntu-x86-64-avx2.tar
  tar -xf sf.tar
  mkdir -p depth-classes
  javac -d depth-classes -cp lab-jars/base.jar "$data/a417664c/Depth.java"
  java --add-modules jdk.incubator.vector -cp lab-jars/base.jar:depth-classes Depth lab/refute.tsv "$net" > lab-out/finished.out
  python3 lab/refute.py lab/refute.tsv stockfish/stockfish-ubuntu-x86-64-avx2 lab-out/finished.out | tee lab-out/refute.out
  ;;
wide)
  python3 lab/wide.py input > wide.in
  split -n r/4 -d wide.in wide-part-
  mkdir -p logger
  cp "$searcher" logger/Searcher.java
  patch -s logger/Searcher.java "$data/a417664c/logger.patch"
  javac -d logger -cp lab-jars/base.jar logger/Searcher.java "$data/a417664c/Cases.java" "$data/a417664c/Depth.java"
  for p in wide-part-0?; do
    java --add-modules jdk.incubator.vector -Xmx2g -cp logger:lab-jars/base.jar Cases "$p" "$net" 1 "lab-out/$p.tsv" > "$p.log" 2>&1 &
  done
  wait
  wc -l wide.in lab-out/wide-part-*
  python3 lab/wide.py keep lab-out/wide-part-*.tsv > lab-out/kept.tsv
  rm lab-out/wide-part-*.tsv
  wc -l lab-out/kept.tsv
  java --add-modules jdk.incubator.vector -cp lab-jars/base.jar:logger Depth lab/depth.tsv "$net" | tee lab-out/depth.out
  ;;
esac
