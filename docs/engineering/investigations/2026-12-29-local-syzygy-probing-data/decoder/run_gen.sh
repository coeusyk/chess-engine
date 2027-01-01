#!/usr/bin/env bash
# Expected values from python-chess, 4 at a time through the shared CPU slots.
for i in 0 1 2 3 4 5 6 7; do
  @SHARED@/bin/heavy @SHARED@/venv/bin/python @WORK@/work/a-impl/gen_diff.py @WORK@/wt/a/engine-core/src/test/resources/syzygy/generate_expected.py @WORK@/work/a-impl/expected/chunk_$i.txt 2100 524 @WORK@/work/a-impl/chunk_$i @SHARED@/tb/men34 @WORK@/work/a-impl/tb/men5 > @WORK@/work/a-impl/logs/gen_$i.log 2>&1 &
  [ $((i % 4)) = 3 ] && wait
done
wait
echo done
