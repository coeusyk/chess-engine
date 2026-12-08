# Native paired time-to-depth gate for PR #453 (PV node table cutoff, head 54584ea) against develop 6bce67d.
# Production --bench, 31 positions, depth 13, 7 rounds, ordinary benchmark floor of 4,096 MiB.
# The trees differ by design (the fix changes the search), so node counts are not expected to match.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$expected = @{
    'vex-develop.jar' = 'a729c68a56bb8383a287512770bc579c9e97acc85f3fbadd07aae0fa6cfa4089'
    'vex-pvtt.jar'    = '286e1d0e1c2f882157861cc757bd15e507835ed2f4beb84e867c287e72fba4cc'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
