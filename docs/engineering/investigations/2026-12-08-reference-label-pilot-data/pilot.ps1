param(
    [Parameter(Mandatory)][string]$RunDir,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Engine,
    [int]$Depth = 16,
    [int]$HashMb = 64,
    [int]$MaxSeconds = 1800,
    [double]$MaxCpu = 15,
    [int]$MinFreeMiB = 4096
)
# Host preflight (30 one second samples), then the pilot label run at the lowest priority.
$ErrorActionPreference = 'Stop'
$samples = Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 30
$cpu = ($samples | ForEach-Object { $_.CounterSamples[0].CookedValue } | Measure-Object -Average).Average
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
$pre = [ordered]@{ cpu_mean_percent = [math]::Round($cpu, 1); free_mib = $free; max_cpu = $MaxCpu; min_free_mib = $MinFreeMiB }
$pre | ConvertTo-Json | Set-Content (Join-Path $RunDir 'out\preflight.json')
$pre | ConvertTo-Json -Compress
if ($cpu -gt $MaxCpu -or $free -lt $MinFreeMiB) { Write-Output 'PREFLIGHT FAILED'; exit 3 }
$args = @((Join-Path $RunDir 'bin\reference_label_audit.py'), 'label', (Join-Path $RunDir 'out\probe.tsv'),
          (Join-Path $RunDir 'out\probe-labels.tsv'), '--engine', $Engine, '--depth', $Depth, '--hash', $HashMb,
          '--max-seconds', $MaxSeconds)
$p = Start-Process -FilePath $Python -ArgumentList $args -PassThru -NoNewWindow -RedirectStandardOutput (Join-Path $RunDir 'out\label.stdout.txt') -RedirectStandardError (Join-Path $RunDir 'out\label.stderr.txt')
$p.PriorityClass = 'Idle'
$p.WaitForExit()
Write-Output "label exit $($p.ExitCode)"
exit $p.ExitCode
