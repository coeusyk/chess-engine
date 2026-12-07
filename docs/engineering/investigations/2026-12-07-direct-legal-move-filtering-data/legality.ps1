# Direct Legal Move Filtering against develop: the repository gate, then one JFR recording of each build.
# Expects vex-develop.jar, vex-legality.jar, native-bench-pairs.ps1, flux.ps1 and jfr_report.py beside it.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
Set-Content variants-legality.json '[{"name":"develop","jar":"vex-develop.jar","jvmArgs":[]},{"name":"legality","jar":"vex-legality.jar","jvmArgs":[]}]'
& .\native-bench-pairs.ps1 -Variants variants-legality.json -OutDir gate -Pairs 7 -MinFreeMiB 4096
foreach ($name in 'develop', 'legality') { & .\flux.ps1 -Mode jfr -Name $name }
'DONE'
