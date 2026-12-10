# Native paired time to depth of the ply-2 improving candidate (#468, 0945a4d) against the qualified baseline c2ea26d.
# Production --bench, 31 positions, depth 13, 7 rounds, ordinary benchmark floor of 4,096 MiB. Recorded as a diagnostic:
# the owner decided the 1.05 threshold is not an automatic rejection for this behaviour-changing fix (2026-12-09).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine or Cute Chess is running' }
$expected = @{
    'vex-base.jar'      = 'fd70847988407953a9d1f83bf1efd57dcd7577cbe804b6ff23a57e8eea7763ee'
    'vex-improving.jar' = '8ff8fe5f095dfab0b624e3529a4abd30f9357f4a488fa67827b4d65e17b793da'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
