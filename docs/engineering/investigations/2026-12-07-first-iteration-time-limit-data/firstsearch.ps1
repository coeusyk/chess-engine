# First-iteration time limit fix (#424) against develop: the repository gate, the timed path (also for Direct Legal
# Move Filtering, #425), and the first search of fresh processes at short clocks.
# Expects vex-develop.jar, vex-firstsearch.jar, vex-legality.jar, corpus.txt, native-bench-pairs.ps1, TimedDepth.java
# and ColdStart.java beside it.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
# Each jar must be the one recorded for this session before any round runs.
$expected = @{
    'vex-develop.jar'     = '2919d20a2f49d1bc8d03d852f5bd9e722f680a858ee8729d2bbda6c75aedb5ab'
    'vex-firstsearch.jar' = 'f71720be63b23f37060acd35f671f9836ff9e69183d3c97318bd35e020182012'
    'vex-legality.jar'    = '5919cf1176d9962a12dc91519c1bede2c9d7b6e6f6d023f272faae7adcd1a798'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
Set-Content variants-firstsearch.json '[{"name":"develop","jar":"vex-develop.jar","jvmArgs":[]},{"name":"firstsearch","jar":"vex-firstsearch.jar","jvmArgs":[]}]'
& .\native-bench-pairs.ps1 -Variants variants-firstsearch.json -OutDir gate -Pairs 7 -MinFreeMiB 4096

$samples = 1..6 | ForEach-Object { (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue; Start-Sleep -Seconds 5 }
$cpu = [math]::Round(($samples | Measure-Object -Average).Average, 1)
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
Set-Content timed-preflight.json (@{ cpu_mean_percent = $cpu; free_mib = $free; max_cpu = 15; min_free_mib = 4096 } | ConvertTo-Json)
"timed preflight cpu=$cpu free_mib=$free"
if ($cpu -gt 15 -or $free -lt 4096) { throw 'Preflight failed' }
$ErrorActionPreference = 'Continue'
$names = 'develop', 'firstsearch', 'legality'
$records = @()
foreach ($pair in 1..7) {
    $shift = ($pair - 1) % $names.Count
    $order = 0..($names.Count - 1) | ForEach-Object { $names[($_ + $shift) % $names.Count] }
    foreach ($name in $order) {
        $out = & java --add-modules jdk.incubator.vector -cp "vex-$name.jar" TimedDepth.java depth 2>$null | Select-Object -Last 1
        if ($LASTEXITCODE -ne 0) { throw "$name exited $LASTEXITCODE" }
        $nodes, $ms = $out -split ' '
        $records += [ordered]@{ pair = $pair; variant = $name; nodes = [long]$nodes; time_ms = [long]$ms; nps = [long]([long]$nodes * 1000 / [long]$ms) }
        "timed pair $pair $name $nodes $ms"
    }
}
$records | ConvertTo-Json | Set-Content timed-runs.json

$cold = & java ColdStart.java 20 vex-develop.jar vex-firstsearch.jar 'wtime 1000 btime 1000' 'wtime 100 btime 100' 'movetime 50' 'movetime 150'
if ($LASTEXITCODE -ne 0) { throw "ColdStart exited $LASTEXITCODE" }
Set-Content coldstart.tsv $cold
$cold | Where-Object { $_ -like 'SUMMARY*' }
'DONE'
