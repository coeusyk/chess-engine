# Native paired time to depth of the v0.8.0 release candidate (engine-uci-0.8.0.jar from release/0.8.0-prep 9fdab28,
# class files identical to the cumulative SPRT jar) against the published v0.7.0 asset. Production --bench, 31
# positions, depth 13, 7 rounds, ordinary benchmark floor of 4,096 MiB. Refuses to start while Cute Chess runs.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine or Cute Chess is running' }
$expected = @{
    'vex-v070.jar' = '6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e'
    'vex-080.jar'  = 'f4ba4907cc693dce9d34bd2ab64acedde9e49c9370a8ed6b2364482c0e45ec1f'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
