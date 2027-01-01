#!/bin/bash
# lane.sh FILE : runs the lines of a queue file one after the other. The file is read again before each line, so lines can be added
# or removed while it runs. A finished line is marked. Nothing new starts after the time in tt/stop-at (UTC, HHMM).
cd "$(dirname "$0")"; . ../release-0100/env.sh; export PY12 RUN
while :; do
  n=$(grep -n -m1 -v '^#\|^$' "$1" | cut -d: -f1); [ -z "$n" ] && { [ -e tt/lanes-close ] && exit 0; sleep 5; continue; }
  [ "$(date +%H%M)" -ge "$(cat tt/stop-at)" ] && [ "$(date +%H%M)" -lt 1200 ] && exit 0
  c=$(sed -n "${n}p" "$1"); python3 - "$1" "$n" <<'P'
import sys
p,n=sys.argv[1],int(sys.argv[2]); l=open(p).read().split('\n'); l[n-1]='#done '+l[n-1]; open(p,'w').write('\n'.join(l))
P
  s=$(date +%s); bash -c "$c" >> tt/lane.log 2>&1; r=$?; echo "$(date -u +%FT%TZ) $(( $(date +%s)-s )) s status $r | $c" >> tt/lane-times.log
done
