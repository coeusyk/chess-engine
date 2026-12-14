# Native paired time to depth of the proposed v0.8.1 candidate (bfc4afe: develop f6cc87f plus #475 7c1570d) against
# the published v0.8.0 jar: production --bench, 31 positions, depth 13, 7 rounds, benchmark memory floor of 4,096 MiB;
# bench_gate.py fails above a median time ratio of 1.05 and warns above 1.03. The trees differ (30 of 31 positions),
# so the ratio is a slowdown guard and a cumulative throughput record, not a same-tree NPS claim.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine or Cute Chess is running' }
$expected = @{
    'vex-v080.jar' = 'd14ddf352b5c14cf74df1299de59e4818592fcd3e3af3317181c91406708d7ed'
    'vex-rc081.jar' = 'fd9e08841845417a96ff0f80b2fc7d2972fd3d2574e5d304c2bcf8fbab4b5c60'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096
'DONE'
