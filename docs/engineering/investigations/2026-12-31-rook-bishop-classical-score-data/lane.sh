#!/bin/bash
# lane.sh QUEUE                    runs the lines of a queue file one after the other and ends when none is left. Lines can be added while it runs.
#                                  A line becomes "#running", then "#done" or "#failed CODE". A failed line does not stop the lines after it.
# lane.sh wait MINUTES QUEUE...    ends as soon as one of these is true, whichever comes first:
#                                  9 a wrong call, or a queue that does not exist
#                                  0 every line is done   1 a line failed   2 work is left and its runner is gone   3 the minutes are over
cd "$(dirname "$0")" || exit 9
mark() { python3 - "$1" "$2" "$3" <<'P'
import os, sys
path, n, word = sys.argv[1], int(sys.argv[2]) - 1, sys.argv[3]
lines = open(path).read().split("\n")
lines[n] = word + " " + lines[n].removeprefix("#running ")
open(path + ".new", "w").write("\n".join(lines))
os.replace(path + ".new", path)  # in one step, a reader never sees a half-written queue
P
}
if [ "$1" = wait ]; then
  [[ "$2" =~ ^[0-9]+$ ]] && [ $# -ge 3 ] || { echo "usage: lane.sh wait MINUTES QUEUE..."; exit 9; }
  for q in "${@:3}"; do [ -s "$q" ] || { echo "$q: no such queue, or an empty one"; exit 9; }; done
  end=$(( $(date +%s) + $2 * 60 )); shift 2
  while :; do
    grep -Hn '^#failed' "$@" && exit 1
    left=0
    for q in "$@"; do
      grep -q '^#running\|^[^#]' "$q" || continue
      left=1
      # Looked at twice: a runner that has just ended may have marked its last line in between.
      pid=$(cat "$q.pid" 2>/dev/null) && kill -0 "$pid" 2>/dev/null && continue
      sleep 1; grep -q '^#running\|^[^#]' "$q" && { echo "$q: work is left and no runner is alive"; exit 2; }
    done
    [ $left = 0 ] && exit 0
    [ "$(date +%s)" -ge $end ] && { echo "time is over, still open:"; grep -Hn '^#running\|^[^#]' "$@"; exit 3; }
    sleep "${LANE_POLL:-5}"
  done
fi
q=$1; echo $$ > "$q.pid"; [ -e ../release-0100/env.sh ] && . ../release-0100/env.sh; export PY12 RUN
while n=$(grep -n -m1 '^[^#]' "$q" | cut -d: -f1); [ -n "$n" ]; do
  c=$(sed -n "${n}p" "$q"); mark "$q" "$n" "#running"; s=$(date +%s)
  bash -o pipefail -c "$c" >> "$q.log" 2>&1; r=$?   # kept at once, any other command replaces it
  [ $r = 0 ] && mark "$q" "$n" "#done" || mark "$q" "$n" "#failed $r"
  echo "$(date -u +%FT%TZ) $(( $(date +%s) - s )) s exit $r | $c" >> "$q.times"
done
