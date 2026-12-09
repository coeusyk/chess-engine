#!/bin/bash
# Stage 4 launcher (#410, the end vector against production). Runs from the repository root of the worktree.
# Same run folder, jar, config and opening book as stages 2 and 3. `final` is the final vector of stage 3's run_end
# (LMR_LOG_DIVISOR_X100 176, RFP_MARGIN 86). 400 games, seed 20261203, as preregistered. CUTECHESS must be set.
# Hard stop: 0.4 h (1,440 s) after the first game, by the stop file of end/match.log.
set -u
RUN=runs/spsa-410-confirm
: "${CUTECHESS:?set CUTECHESS}"
flock /dev/shm/vex-coord/vex.lock python3 tools/run_with_monitor.py --out-dir $RUN/monitor-end -- \
  python3 tools/spsa_tune.py match --config $RUN/config-defect.json --jar $RUN/vex.jar \
    --openings-file tools/noob_3moves.epd --run-dir $RUN --label end --games 400 --seed 20261203 \
    --new final --old production > $RUN/launch-stage4.out 2>&1 &
WPID=$!
echo $WPID > $RUN/wrapper-stage4.pid
first=""
while kill -0 $WPID 2>/dev/null; do
  if [ -z "$first" ] && grep -qs "Started game" $RUN/end/match.log; then
    first=$(date +%s); echo "first game at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch-stage4.out
  fi
  if [ -n "$first" ] && [ $(( $(date +%s) - first )) -gt 1440 ]; then
    echo "hard stop at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch-stage4.out
    python3 tools/match_stop.py $RUN/end/match.log >> $RUN/watch-stage4.out 2>&1
    first=""; sleep 60
  fi
  sleep 5
done
wait $WPID
echo "wrapper exited $? at $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $RUN/watch-stage4.out
