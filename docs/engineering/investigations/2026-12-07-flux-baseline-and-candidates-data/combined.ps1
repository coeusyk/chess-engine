# Native checks of the combined candidate (#419, #420, #421) against develop. Expects vex-dev.jar, vex-combined.jar,
# corpus.txt, native-bench-pairs.ps1, TimedDepth.java and ColdStart.java beside it (vex-b1.jar and vex-b2b.jar too for
# the last step). Results are written to files here. Signatures are not part of this: they do not depend on the host.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
Set-Content variants-combined.json '[{"name":"dev","jar":"vex-dev.jar","jvmArgs":[]},{"name":"combined","jar":"vex-combined.jar","jvmArgs":[]}]'

# 1. Repository gate: --bench, 7 rounds (the script runs its own preflight).
& .\native-bench-pairs.ps1 -Variants variants-combined.json -OutDir bench-gate

# 2. Timed path: fixed depth 13 under a one hour movetime, 7 alternating rounds.
$samples = 1..6 | ForEach-Object { (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue; Start-Sleep -Seconds 5 }
$cpu = [math]::Round(($samples | Measure-Object -Average).Average, 1)
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
Set-Content timed-preflight.json (@{ cpu_mean_percent = $cpu; free_mib = $free } | ConvertTo-Json)
"timed preflight cpu=$cpu free_mib=$free"
if ($cpu -gt 15 -or $free -lt 8192) { throw 'Preflight failed' }
$ErrorActionPreference = 'Continue'
$records = @()
foreach ($pair in 1..7) {
    $order = if ($pair % 2) { 'dev', 'combined' } else { 'combined', 'dev' }
    foreach ($name in $order) {
        $out = & java --add-modules jdk.incubator.vector -cp "vex-$name.jar" TimedDepth.java depth 2>$null | Select-Object -Last 1
        if ($LASTEXITCODE -ne 0) { throw "$name exited $LASTEXITCODE" }
        $nodes, $ms = $out -split ' '
        $records += [ordered]@{ pair = $pair; variant = $name; nodes = [long]$nodes; time_ms = [long]$ms; nps = [long]([long]$nodes * 1000 / [long]$ms) }
        "timed pair $pair $name $nodes $ms"
    }
}
$records | ConvertTo-Json | Set-Content timed-runs.json

# 3. movetime 100 overshoot as TimedDepth defines it (includes searcher and table setup), 5 alternating rounds.
$over = foreach ($round in 1..5) {
    $order = if ($round % 2) { 'dev', 'combined' } else { 'combined', 'dev' }
    foreach ($name in $order) {
        $line = & java --add-modules jdk.incubator.vector -cp "vex-$name.jar" TimedDepth.java overshoot 2>$null | Select-Object -Last 1
        "round $round $name $line"
    }
}
Set-Content overshoot.txt $over
$over

# 4. First search of a cold process at very short limits.
$cold = & java ColdStart.java 40 vex-dev.jar vex-combined.jar
if ($LASTEXITCODE -ne 0) { throw "ColdStart exited $LASTEXITCODE" }
Set-Content coldstart.tsv $cold
$cold | Where-Object { $_ -like 'SUMMARY*' }

# 5. Preparation only, not a gate for the three pull requests: the B2b draft against its parent (#420).
if (Test-Path vex-b2b.jar) {
    Set-Content variants-b2b.json '[{"name":"b1","jar":"vex-b1.jar","jvmArgs":[]},{"name":"b2b","jar":"vex-b2b.jar","jvmArgs":[]}]'
    $ErrorActionPreference = 'Stop'
    & .\native-bench-pairs.ps1 -Variants variants-b2b.json -OutDir b2b-gate
}
'DONE'
