# Native paired time-to-depth gate for PR #452 (search parameter exposure, head 68378d7) against develop 4b922f5.
# Production --bench, 31 positions, depth 13, 7 rounds, ordinary benchmark floor of 4,096 MiB.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$expected = @{
    'vex-develop.jar' = '03f62994c10b8d2d5ad1a53ecc34e9fa51e7daaab1b84d2a3d5f5f89f0834951'
    'vex-params.jar'  = '8e7832f2ec75a67101c0e599469083c93e5832ab60eba8baef865d9d77d9c6ab'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
