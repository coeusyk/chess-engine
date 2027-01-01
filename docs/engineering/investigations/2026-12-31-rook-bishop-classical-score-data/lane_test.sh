#!/bin/bash
# lane_test.sh : the coordinator ends in each of the four ways, and the old pair of script and waiter does not. About 10 seconds, no engine.
here=$(cd "$(dirname "$0")" && pwd); d=$(mktemp -d); trap 'pkill -P $$ 2>/dev/null; rm -rf "$d"' EXIT; cp "$here/lane.sh" "$d/"; cd "$d"; export LANE_POLL=1; bad=0
check() { [ "$2" = "$3" ] && echo "ok    $1" || { echo "WRONG $1: exit $2, expected $3"; bad=1; }; }
printf 'true\nsleep 1\n' > a; ./lane.sh a & ./lane.sh wait 1 a > /dev/null; check "all lines done" $? 0
printf 'false\ntouch after\n' > b; ./lane.sh b & s=$SECONDS; ./lane.sh wait 1 b > /dev/null; check "a failed step ends the wait" $? 1
[ $((SECONDS - s)) -le 5 ]; check "  and within 5 seconds" $? 0; wait; [ -e after ]; check "  and the lines after it still ran" $? 0; grep -q '^#failed 1 false' b; check "  and its exit code is on record" $? 0
printf 'python3 -c "import sys; sys.exit(7)" | cat\n' > c; ./lane.sh c; grep -q '^#failed 7' c; check "a code of a script inside a pipe" $? 0
printf 'sleep 30\n' > e; ./lane.sh e & sleep 1; kill $!; ./lane.sh wait 1 e > /dev/null; check "a killed runner ends the wait" $? 2
printf 'sleep 30\n' > f; ./lane.sh f & ./lane.sh wait 0 f > /dev/null; check "the time limit ends the wait" $? 3
timeout 5 ./lane.sh wait 1 nothere > /dev/null; check "a queue that does not exist is refused" $? 9
timeout 5 ./lane.sh wait 1 > /dev/null < /dev/zero; check "a wait without a queue is refused" $? 9
timeout 5 ./lane.sh wait soon a > /dev/null; check "a limit that is no number is refused" $? 9
for i in $(seq 40); do echo true; done > g; ./lane.sh g & sleep 0.2; LANE_POLL=0 ./lane.sh wait 1 g > /dev/null; grep -q '^[^#]\|^#running' g; check "forty quick lines, read without a pause: none is missed" $? 1
if [ -e "$here/lane-old.sh" ]; then  # the pair of 2026-12-31: a step that fails before it writes its result, and a wait for that result
  mkdir -p old/tt; cp "$here/lane-old.sh" old/lane.sh; echo 9999 > old/tt/stop-at; mkdir release-0100; touch release-0100/env.sh
  printf 'false\n' > old/tt/q; (cd old && touch tt/lanes-close && sed -i 's/exit 0; sleep 5/exit 0; sleep 1/' lane.sh && bash lane.sh tt/q)
  grep -q 'status 0' old/tt/lane-times.log; check "the old script records a failed step as status 0" $? 0
  timeout 5 bash -c 'while [ ! -e result ]; do sleep 1; done'; check "the old wait is still waiting when it is cut off after 5 seconds" $? 124
fi
exit $bad
