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
esac
