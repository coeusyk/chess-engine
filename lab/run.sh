#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json): <study>-<evaluator>. Results go to lab-out/.
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
study=${SHARD%-*}
ev=${SHARD#*-}
E=classical
[ "$ev" = nnue ] && E=$NET
export NET E ev
case "$study" in
  sig)
    for s in "bench31 13" "middle40 12"; do
      for k in base feat featoff cand candoff; do echo "$s $k"; done
    done | xargs -P 4 -n 3 bash -c '
      jar=${2%off}; off=()
      [ "$jar" != "$2" ] && off=(-Dvex.off=promo_order)
      python3 lab/sig.py "lab-jars/$jar.jar" "$E" "lab/$0.fens" "$1" "lab-out/sig-$ev-$0-$2.json" "${off[@]}"'
    python3 lab/sig_summary.py "$ev" | tee "lab-out/summary-$SHARD.txt"
    ;;
  mates)
    for b in base feat; do for i in 0 1 2 3; do echo "$b $i"; done; done | xargs -P 4 -n 2 bash -c '
      python3 lab/mates.py docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py \
        "lab-jars/$0.jar" "$NET" lab/mates.tsv "$ev" "$1" 4 1000000 "lab-out/mates-$ev-$0-$1.jsonl"'
    python3 lab/mate_compare.py "$ev" "$NET" | tee "lab-out/summary-$SHARD.txt"
    ;;
  games)
    for i in 0 1 2 3; do echo "$i"; done | xargs -P 4 -n 1 bash -c '
      python3 lab/games.py lab-jars/cand.jar "$E" docs/architecture/research/release-strength-sprt-v0.5.7-v0.6.0/openings-v1.epd \
        200 "$0" 4 100000 "lab-out/games-$ev-$0.jsonl"'
    python3 lab/games_summary.py "$ev" | tee "lab-out/summary-$SHARD.txt"
    ;;
  trace)
    mvn -B -pl engine-core test -Dtest='UnprovenMateScoreTest#labTraceMatedWindowNodes' \
      -Dsurefire.failIfNoSpecifiedTests=false > lab-out/trace-mvn.log 2>&1 || true
    grep '^LAB' lab-out/trace-mvn.log > lab-out/trace.txt || true
    wc -l lab-out/trace.txt; head -c 30000 lab-out/trace.txt
    python3 lab/probe.py lab-jars/feat.jar networks/empyrean-1/empyrean-1.nnue "8/4k3/8/4P3/8/8/R7/4K3 w - - 0 1" 14 \
      | tee lab-out/probe-e5.txt
    ;;
  suite)
    git worktree add --detach ../suite-src af84f29f
    (cd ../suite-src && mvn -B verify -Dmaven.test.failure.ignore=true) > lab-out/suite.log 2>&1 || true
    grep -E 'Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$|Tests in error|^\[ERROR\]   |BUILD|Reactor Summary|SUCCESS|FAILURE' \
      lab-out/suite.log | tee lab-out/suite.txt
    # The seed of the proposed match, built from two numbers so that this script does not contain it.
    SEED=$((20261800 + 53))
    echo "seed $SEED commits $(git log --all --oneline -S"$SEED" | wc -l) files $(git grep -I -l "$SEED" $(git for-each-ref --format='%(refname)' refs/remotes refs/tags) | wc -l)" | tee lab-out/seed.txt
    ;;
  mutants)
    # The ordering tests on the feature head, unchanged and then with one scoring path moved too high.
    lab=$PWD
    git worktree add --detach ../mut-src 54c7adea
    for m in none "$lab"/lab/mutants/*.patch; do
      git -C ../mut-src checkout -q -- .
      [ "$m" = none ] || git -C ../mut-src apply "$m"
      echo "== $(basename "$m" .patch) $(git -C ../mut-src diff --shortstat)"
      (cd ../mut-src && mvn -B -pl engine-core test -Dtest=QuietPromotionOrderingTest 2>&1) \
        | grep -E 'Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$|^\[ERROR\]   |BUILD' || true
    done | tee lab-out/mutants.txt
    ;;
esac
