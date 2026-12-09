# Native paired time-to-depth gate for the isolated and doubled pawn parameters (#411, branch feat/pawn-structure-params)
# against develop 9007e11. Production --bench, 31 positions, depth 13, 7 rounds, ordinary benchmark floor of 4,096 MiB.
# The search is unchanged by design, so node counts must be equal.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$expected = @{
    'vex-develop.jar' = '55de2be9595fd54be8e8c2d4d516561af6815e1a86d67e3d8109e3d1009f6291'
    'vex-pawn.jar'    = '93489a6eddfa6645735486666739c68e42d874d152e8f6ff81d925434da78f13'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
