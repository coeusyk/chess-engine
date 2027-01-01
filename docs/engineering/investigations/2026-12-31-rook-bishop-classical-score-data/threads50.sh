#!/bin/bash
# threads50.sh JAR : the registered 50 searches of 5 seconds with four threads (on two processors here), with Empyrean I and with h512_s8_a
cd "$(dirname "$0")"; . ../release-0100/env.sh; D=../../chess-engine/docs/engineering/investigations; mkdir -p rc/threads
for n in net:$RUN/empyrean-1.nnue h512:$(readlink -f ../h512-heads/qualification/h512_s8_a.nnue); do o=rc/threads/$1-${n%%:*}.jsonl; rm -f $o
  $PY12 -I $D/2026-12-18-empyrean-1-qualification-data/step1.py threads $(readlink -f jars/$1.jar) ${n#*:} ../h512-heads/qualification/threads.fens $o || exit 1
  $PY12 -I $D/2026-12-23-h512-s8a-production-qualification-data/analyze_stage1.py threads $o | tee $o.verdict | grep -q '"pass": true' || exit 1; done
