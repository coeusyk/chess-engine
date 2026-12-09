#!/bin/bash
# Stage 3 launcher (#410, the SPSA loop from the planted defect). Runs from the repository root of the worktree.
# Same run folder, jar, config and opening book as stage 2. CUTECHESS must be set in the environment by the caller.
# Hard stop: 2.4 h (8,640 s) after the first game of the first iteration. Past it, the stop file of the newest
# iteration log is written every 10 s until the loop exits, so a running match is stopped (a discard that ends the
# run) and a match that is still in its preflight is never launched.
set -u
RUN=runs/spsa-410-confirm
: "${CUTECHESS:?set CUTECHESS}"
flock /dev/shm/vex-coord/vex.lock python3 tools/run_with_monitor.py --out-dir $RUN/monitor-loop -- \
  python3 tools/spsa_tune.py run --config $RUN/config-defect.json --jar $RUN/vex.jar \
    --openings-file tools/noob_3moves.epd --run-dir $RUN > $RUN/launch-stage3.out 2>&1 &
WPID=$!
echo $WPID > $RUN/wrapper-stage3.pid
first=""
stopping=""
while kill -0 $WPID 2>/dev/null; do
  if [ -z "$first" ] && grep -qs "Started game" $RUN/iter-0001-attempt-1/match.log; then
    first=$(date +%s); echo "first game at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch-stage3.out
  fi
  if [ -n "$first" ] && [ $(( $(date +%s) - first )) -gt 8640 ]; then
    if [ -z "$stopping" ]; then stopping=1; echo "hard stop at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch-stage3.out; fi
    latest=$(ls -d $RUN/iter-* 2>/dev/null | sort | tail -1)
    [ -n "$latest" ] && python3 tools/match_stop.py $latest/match.log >> $RUN/watch-stage3.out 2>&1
    sleep 10
    continue
  fi
  sleep 5
done
wait $WPID
echo "wrapper exited $? at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch-stage3.out
