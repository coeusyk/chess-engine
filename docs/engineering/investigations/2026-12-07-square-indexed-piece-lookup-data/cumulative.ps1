# Cumulative Flux comparison on native Windows: the published v0.7.0 jar, merged develop (with Direct Legal Move
# Filtering, Direct Static Exchange Evaluation and the first-iteration time limit) and develop plus Square-Indexed
# Piece Lookup (PR #434). Depth 13 (7 rounds, also the gate for #434 against develop) and depth 16 (5 rounds), then
# one JFR recording each of develop and lookup at depth 13.
# Expects vex-v070.jar, vex-develop.jar, vex-lookup.jar, native-bench-pairs.ps1 (with -Depth), flux.ps1, corpus.txt and
# ReleaseComparisonHarness.java beside it.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$expected = @{
    'vex-v070.jar'    = '6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e'
    'vex-develop.jar' = '9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847'
    'vex-lookup.jar'  = '9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
Set-Content variants.json '[{"name":"v070","jar":"vex-v070.jar","jvmArgs":[]},{"name":"develop","jar":"vex-develop.jar","jvmArgs":[]},{"name":"lookup","jar":"vex-lookup.jar","jvmArgs":[]}]'
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d16 -Pairs 5 -Depth 16 -MinFreeMiB 4096
foreach ($name in 'develop', 'lookup') { & .\flux.ps1 -Mode jfr -Name $name }
'DONE'
