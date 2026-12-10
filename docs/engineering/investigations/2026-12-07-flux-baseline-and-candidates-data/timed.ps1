# Seven alternating rounds of TimedDepth for vex-dev.jar and vex-b4.jar, then the movetime overshoot of both.
# Same preflight as native-bench-pairs.ps1. Output: timed-runs.json (the shape bench_gate.py reads).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess* -ErrorAction SilentlyContinue) { throw 'Cute Chess is running' }
$samples = 1..6 | ForEach-Object { (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue; Start-Sleep -Seconds 5 }
$cpu = [math]::Round(($samples | Measure-Object -Average).Average, 1)
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
"preflight cpu=$cpu free_mib=$free"
if ($cpu -gt 15 -or $free -lt 8192) { throw 'Preflight failed' }
$ErrorActionPreference = 'Continue'
$records = @()
foreach ($pair in 1..7) {
    $order = if ($pair % 2) { 'dev', 'b4' } else { 'b4', 'dev' }
    foreach ($name in $order) {
        $out = & java --add-modules jdk.incubator.vector -cp "vex-$name.jar" TimedDepth.java depth 2>$null | Select-Object -Last 1
        if ($LASTEXITCODE -ne 0) { throw "$name exited $LASTEXITCODE" }
        $nodes, $ms = $out -split ' '
        $records += [ordered]@{ pair = $pair; variant = $name; nodes = [long]$nodes; time_ms = [long]$ms; nps = [long]([long]$nodes * 1000 / [long]$ms) }
        "pair $pair $name $nodes $ms"
    }
}
$records | ConvertTo-Json | Set-Content timed-runs.json
foreach ($name in 'dev', 'b4') {
    $line = & java --add-modules jdk.incubator.vector -cp "vex-$name.jar" TimedDepth.java overshoot 2>$null | Select-Object -Last 1
    "$name $line"
}
