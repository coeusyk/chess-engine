# Native paired time to depth of a staged TT-first move generation candidate (#474, 273f262). Keep rule preregistered before the change: median time ratio 0.97 or better.
# Against the integrated develop baseline 95c3fde (engine identical to develop). Identical 31 position node signature checked before the run.
# Production --bench, 31 positions, depth 13, 7 rounds, benchmark memory floor of 4,096 MiB.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine or Cute Chess is running' }
$expected = @{
    'vex-base.jar' = 'cb5da768c84eafc9505441f60c22b13657c5471e5953b86cee4af1309f317f75'
    'vex-ttfirst.jar' = '4d07dea95a230bd1ae57430ed95d5305808b83571c1dd7e816c5cbd7cb658f2a'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
