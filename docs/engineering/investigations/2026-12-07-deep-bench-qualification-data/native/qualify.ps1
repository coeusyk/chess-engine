# Deeper bench workload qualification on native Windows. Reuses native-bench-pairs.ps1 with -Depth.
#   1. depth 16: the same develop jar under two names, 5 alternating rounds (A/A), to measure the time ratio
#      noise, runtime and NPS at the proposed extended depth
#   2. depth 20: one run of the same jar, to measure runtime and nodes, not as a paired workload
# Expects vex-develop.jar and native-bench-pairs.ps1 (with -Depth) beside it.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$expected = '2919d20a2f49d1bc8d03d852f5bd9e722f680a858ee8729d2bbda6c75aedb5ab'
$actual = (Get-FileHash vex-develop.jar -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw "vex-develop.jar is $actual, expected $expected" }
Set-Content variants-aa.json '[{"name":"refA","jar":"vex-develop.jar","jvmArgs":[]},{"name":"refB","jar":"vex-develop.jar","jvmArgs":[]}]'
Set-Content variants-one.json '[{"name":"ref","jar":"vex-develop.jar","jvmArgs":[]}]'
& .\native-bench-pairs.ps1 -Variants variants-aa.json -OutDir d16-aa -Pairs 5 -Depth 16 -MinFreeMiB 4096
& .\native-bench-pairs.ps1 -Variants variants-one.json -OutDir d20-one -Pairs 1 -Depth 20 -MinFreeMiB 4096
'DONE'
