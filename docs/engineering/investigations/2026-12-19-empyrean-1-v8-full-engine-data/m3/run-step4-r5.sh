#!/bin/bash
# Revision 5, slice M3: step 4 of the Empyrean I qualification for V8 and for its base C in one session, native Windows,
# the same scripts and settings as run-step4-C.sh, plus V8's network time to depth against C's and the 30-second memory
# series of revision 3's script. Run from the run folder with VEX_PWSH set to PowerShell 7. Each bench script refuses
# to start on a busy host (mean CPU above 15 percent or under 4,096 MiB free).
set -eu
P="$VEX_PWSH"
C=assets/base-0a1abb9d-bundled.jar
V=assets/v8-bundled.jar
O=out-r5
mkdir -p $O
"$P" -NoProfile -File bin/native-bench-pairs.ps1 -Variants variants-r5-gate.json -OutDir $O/gate -Pairs 7 -Depth 13 -MinFreeMiB 4096
"$P" -NoProfile -File bin/native-bench-pairs.ps1 -Variants variants-r5-nnue.json -OutDir $O/nnue -Pairs 7 -Depth 13 -MinFreeMiB 4096
"$P" -NoProfile -File bin/native-bench-pairs.ps1 -Variants variants-r5-v8-vs-c.json -OutDir $O/v8-vs-c -Pairs 7 -Depth 13 -MinFreeMiB 4096
"$P" -NoProfile -File bin/native-startup-memory.ps1 -Jar "$V" -OutFile $O/startup-memory-v8.json
"$P" -NoProfile -File bin/native-startup-memory.ps1 -Jar "$C" -OutFile $O/startup-memory-c.json
(cd mem-20261219 && "$P" -NoProfile -File bin/mem-series.ps1 -Variants r5-series.json -OutFile ../$O/series.json -Rounds 3 -TimeoutSeconds 90)
echo "revision 5 step 4 runs finished"
