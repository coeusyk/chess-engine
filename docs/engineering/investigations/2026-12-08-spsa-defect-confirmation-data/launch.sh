#!/bin/bash
# Stage 2 launcher: runs from the repository root. Writes the wrapper PID to runs/spsa-410-confirm/wrapper.pid
RUN=runs/spsa-410-confirm
flock /dev/shm/vex-coord/vex.lock python3 tools/run_with_monitor.py --out-dir $RUN/monitor-confirm -- \
  python3 tools/spsa_tune.py match --config $RUN/config-defect.json --jar $RUN/vex.jar \
    --openings-file tools/noob_3moves.epd --run-dir $RUN --label confirm --games 100 --seed 20261202 \
    --new start --old production > $RUN/launch.out 2>&1 &
echo $! > $RUN/wrapper.pid
WPID=$!
# hard stop watcher: 0.2 h = 720 s after the first game
first=""
while kill -0 $WPID 2>/dev/null; do
  if [ -z "$first" ] && [ -s $RUN/confirm/match.log ] && grep -q "Started game" $RUN/confirm/match.log 2>/dev/null; then
    first=$(date +%s); echo "first game at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch.out
  fi
  if [ -n "$first" ] && [ $(( $(date +%s) - first )) -gt 720 ]; then
    echo "hard stop at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch.out
    python3 tools/match_stop.py $RUN/confirm/match.log >> $RUN/watch.out 2>&1
    first=""; sleep 60
  fi
  sleep 5
done
wait $WPID
echo "wrapper exited $? at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch.out
