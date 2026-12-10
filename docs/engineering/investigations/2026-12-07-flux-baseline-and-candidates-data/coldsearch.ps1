# ColdStart with limits long enough for the search to start, behind the usual preflight.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Process cutechess*, stockfish* -ErrorAction SilentlyContinue) { throw 'A match engine is running' }
$samples = 1..6 | ForEach-Object { (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue; Start-Sleep -Seconds 5 }
$cpu = [math]::Round(($samples | Measure-Object -Average).Average, 1)
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
Set-Content coldsearch-preflight.json (@{ cpu_mean_percent = $cpu; free_mib = $free } | ConvertTo-Json)
"preflight cpu=$cpu free_mib=$free"
if ($cpu -gt 15 -or $free -lt 8192) { throw 'Preflight failed' }
$ErrorActionPreference = 'Continue'
$out = & java ColdStart.java 40 vex-dev.jar vex-combined.jar 'movetime 150' 'movetime 300' 'movetime 600'
if ($LASTEXITCODE -ne 0) { throw "ColdStart exited $LASTEXITCODE" }
Set-Content coldsearch.tsv $out
$out | Where-Object { $_ -like 'SUMMARY*' }
