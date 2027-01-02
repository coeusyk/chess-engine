<#
.SYNOPSIS
  Alternating-order native bench runs of several jar and JVM option variants, with a per-variant summary.

.DESCRIPTION
  Reads a variants file (JSON array of { "name", "jar", "jvmArgs": [..], "appArgs": [..] }), runs `--bench` for every variant
  once per pair, rotates the order each pair so no variant is always first, and writes raw output, one JSON
  record per run and a summary (nodes, time, NPS: median, mean, stdev, min, max) into OutDir.
  A variant measures Classical, the evaluator of the recorded series, unless its appArgs name another one with
  `--eval-type NNUE`. The evaluator is always passed and recorded, so the default of a jar decides nothing.
  Intended for native Windows (the absolute NPS floor in CLAUDE.md section 4 is only valid there).
  It refuses to start when the host is busy: mean CPU over a short sample above MaxCpuPercent, or free
  physical memory below MinFreeMiB.

.PARAMETER Variants  Path to the variants JSON file. Jar paths are resolved relative to the file.
.PARAMETER OutDir    Output folder, created if missing and must be empty of earlier results.
.PARAMETER Pairs     Number of rounds (default 7).
.PARAMETER Depth     Bench depth passed to `--bench` (default 13, the routine gate depth).
#>
param(
    [Parameter(Mandatory = $true)][string]$Variants,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [int]$Pairs = 7,
    [ValidateRange(1, 64)][int]$Depth = 13,
    [double]$MaxCpuPercent = 15,
    [int]$MinFreeMiB = 8192
)

$ErrorActionPreference = 'Stop'
$variantsPath = (Resolve-Path $Variants).Path
$baseDir = Split-Path $variantsPath -Parent
$list = Get-Content $variantsPath -Raw | ConvertFrom-Json
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }
if (Test-Path (Join-Path $OutDir 'summary.json')) { throw "OutDir already holds a summary.json" }

# Preflight: host CPU and free memory
$samples = 1..6 | ForEach-Object {
    (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue
    Start-Sleep -Seconds 5
}
$cpuMean = ($samples | Measure-Object -Average).Average
$freeMiB = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
$pre = [ordered]@{ cpu_mean_percent = [math]::Round($cpuMean, 1); free_mib = $freeMiB; max_cpu = $MaxCpuPercent; min_free_mib = $MinFreeMiB; depth = $Depth }
$pre | ConvertTo-Json | Set-Content (Join-Path $OutDir 'preflight.json')
if ($cpuMean -gt $MaxCpuPercent -or $freeMiB -lt $MinFreeMiB) { throw "Preflight failed: $($pre | ConvertTo-Json -Compress)" }

$jars = @{}
foreach ($v in $list) {
    $p = Join-Path $baseDir $v.jar
    if (-not (Test-Path $p)) { throw "Missing jar $p" }
    $jars[$v.name] = (Get-FileHash $p -Algorithm SHA256).Hash.ToLower()
}
$jars | ConvertTo-Json | Set-Content (Join-Path $OutDir 'jar-sha256.json')

$records = @()
$raw = Join-Path $OutDir 'raw-runs.txt'
for ($pair = 1; $pair -le $Pairs; $pair++) {
    $n = $list.Count
    $shift = ($pair - 1) % $n
    $order = @(); for ($i = 0; $i -lt $n; $i++) { $order += $list[($i + $shift) % $n] }
    foreach ($v in $order) {
        $jar = Join-Path $baseDir $v.jar
        $jvm = @(); if ($v.jvmArgs) { $jvm = @($v.jvmArgs) }
        $app = @(); if ($v.appArgs) { $app = @($v.appArgs) }
        if ($app -notcontains '--eval-type') { $app += @('--eval-type', 'Classical') }
        $start = (Get-Date).ToUniversalTime().ToString('o')
        # The JVM writes its incubator-module warning to stderr; with 'Stop' that merged stream would abort the run.
        $ErrorActionPreference = 'Continue'
        $module = if ($v.plain) { @() } else { @('--add-modules', 'jdk.incubator.vector') }
        $out = & java @module @jvm -jar $jar --bench $Depth @app 2>&1 | Out-String
        $ErrorActionPreference = 'Stop'
        $end = (Get-Date).ToUniversalTime().ToString('o')
        Add-Content $raw "`n=== PAIR=$pair VARIANT=$($v.name) START=$start END=$end ==="
        Add-Content $raw $out
        $nodes = [regex]::Match($out, 'Nodes searched:\s*(\d+)').Groups[1].Value
        $time = [regex]::Match($out, 'Time\s*:\s*(\d+)\s*ms').Groups[1].Value
        $nps = [regex]::Match($out, 'NPS\s*:\s*(\d+)').Groups[1].Value
        $evaluator = [regex]::Match($out, '\| evaluator (\w+)(?: \(([^)]+)\))?')
        if (-not $nodes -or -not $time -or -not $nps) { throw "Could not parse bench output for $($v.name) pair $pair" }
        $records += [pscustomobject]@{ pair = $pair; variant = $v.name; evaluator = $evaluator.Groups[1].Value; network = $evaluator.Groups[2].Value; nodes = [int64]$nodes; time_ms = [int64]$time; nps = [int64]$nps }
    }
}

function Stat($values) {
    $s = $values | Sort-Object
    $n = $s.Count
    $mean = ($s | Measure-Object -Average).Average
    $sd = if ($n -gt 1) { [math]::Sqrt((($s | ForEach-Object { ($_ - $mean) * ($_ - $mean) } | Measure-Object -Sum).Sum) / ($n - 1)) } else { 0 }
    $median = if ($n % 2) { $s[($n - 1) / 2] } else { ($s[$n / 2 - 1] + $s[$n / 2]) / 2 }
    [ordered]@{ n = $n; median = $median; mean = [math]::Round($mean, 1); stdev = [math]::Round($sd, 1); min = $s[0]; max = $s[$n - 1]; values = @($values) }
}
$summary = [ordered]@{ depth = $Depth; variants = [ordered]@{} }
foreach ($v in $list) {
    $r = $records | Where-Object { $_.variant -eq $v.name }
    $summary.variants[$v.name] = [ordered]@{
        jar_sha256 = $jars[$v.name]
        evaluator = @($r.evaluator | Select-Object -Unique) -join ', '
        network = @($r.network | Select-Object -Unique) -join ', '
        nodes = Stat ($r | ForEach-Object { $_.nodes })
        time_ms = Stat ($r | ForEach-Object { $_.time_ms })
        nps = Stat ($r | ForEach-Object { $_.nps })
    }
}
$summary | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $OutDir 'summary.json')
$records | ConvertTo-Json | Set-Content (Join-Path $OutDir 'runs.json')
Write-Output ($summary | ConvertTo-Json -Depth 8)
