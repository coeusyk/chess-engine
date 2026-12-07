# Direct Static Exchange Evaluation (#431) against its parent, Direct Legal Move Filtering (#425): the repository
# gate, then one JFR recording of each build. Expects vex-legality.jar, vex-see.jar, native-bench-pairs.ps1, flux.ps1,
# corpus.txt and ReleaseComparisonHarness.java beside it.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
# Each jar must be the one recorded for this session before any round runs.
$expected = @{
    'vex-legality.jar' = '5919cf1176d9962a12dc91519c1bede2c9d7b6e6f6d023f272faae7adcd1a798'
    'vex-see.jar'      = 'ef69d26aad89294a9d0b692c9e749d0b066d8c58499b073d19b89cbbd408dc24'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
Set-Content variants-see.json '[{"name":"legality","jar":"vex-legality.jar","jvmArgs":[]},{"name":"see","jar":"vex-see.jar","jvmArgs":[]}]'
& .\native-bench-pairs.ps1 -Variants variants-see.json -OutDir gate -Pairs 7 -MinFreeMiB 4096
foreach ($name in 'legality', 'see') { & .\flux.ps1 -Mode jfr -Name $name }
'DONE'
