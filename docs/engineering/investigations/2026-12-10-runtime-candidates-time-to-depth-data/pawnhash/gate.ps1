# Native paired time to depth of the incremental pawn hash candidate (#471, 8b181c3). Gate: bench_gate.py, fail above 1.05, warn above 1.03.
# Against the integrated develop baseline 95c3fde (engine identical to develop). Identical 31 position node signature checked before the run.
# Production --bench, 31 positions, depth 13, 7 rounds, benchmark memory floor of 4,096 MiB.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine or Cute Chess is running' }
$expected = @{
    'vex-base.jar' = 'cb5da768c84eafc9505441f60c22b13657c5471e5953b86cee4af1309f317f75'
    'vex-pawnhash.jar' = 'ca72eee90a03d2cba5d3a624cfaa497c0d0d5ba14559612fd70960baa4c31246'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
