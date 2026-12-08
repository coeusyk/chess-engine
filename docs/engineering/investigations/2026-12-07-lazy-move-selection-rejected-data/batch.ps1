# Native session for three open candidates, each against its own parent:
#   lazy move selection (PR #440) against square-indexed piece lookup (PR #434), kill criterion median ratio <= 0.97;
#   first search budget (PR #438) against develop, the repository gate plus the timed path and fresh-process starts;
#   search feature switches with no property (PR #436) against develop, the repository gate.
# Depth 13, 7 rounds, all five builds in each round. Then the timed path, the fresh-process starts and one JFR of lazy.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$expected = @{
    'vex-develop.jar'  = '9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847'
    'vex-lookup.jar'   = '9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f'
    'vex-lazy.jar'     = 'b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a'
    'vex-budget.jar'   = '373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b'
    'vex-switches.jar' = 'c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf'
}
foreach ($jar in $expected.Keys) {
    $actual = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$jar]) { throw "$jar is $actual, expected $($expected[$jar])" }
}
Set-Content variants.json '[{"name":"develop","jar":"vex-develop.jar","jvmArgs":[]},{"name":"lookup","jar":"vex-lookup.jar","jvmArgs":[]},{"name":"lazy","jar":"vex-lazy.jar","jvmArgs":[]},{"name":"budget","jar":"vex-budget.jar","jvmArgs":[]},{"name":"switches","jar":"vex-switches.jar","jvmArgs":[]}]'
& .\native-bench-pairs.ps1 -Variants variants.json -OutDir d13 -Pairs 7 -Depth 13 -MinFreeMiB 4096

$samples = 1..6 | ForEach-Object { (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue; Start-Sleep -Seconds 5 }
$cpu = [math]::Round(($samples | Measure-Object -Average).Average, 1)
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
Set-Content timed-preflight.json (@{ cpu_mean_percent = $cpu; free_mib = $free; max_cpu = 15; min_free_mib = 4096 } | ConvertTo-Json)
"timed preflight cpu=$cpu free_mib=$free"
if ($cpu -gt 15 -or $free -lt 4096) { throw 'Preflight failed' }
$ErrorActionPreference = 'Continue'
$names = 'develop', 'budget'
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

$cold = & java ColdStart.java 20 vex-develop.jar vex-budget.jar 'wtime 1000 btime 1000' 'wtime 100 btime 100' 'movetime 50' 'movetime 150'
if ($LASTEXITCODE -ne 0) { throw "ColdStart exited $LASTEXITCODE" }
Set-Content coldstart.tsv $cold
$cold | Where-Object { $_ -like 'SUMMARY*' }

& .\flux.ps1 -Mode jfr -Name lazy
'DONE'
