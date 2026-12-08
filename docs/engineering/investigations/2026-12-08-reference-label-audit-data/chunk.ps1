param(
    [Parameter(Mandatory)][string]$RunDir,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Engine,
    [Parameter(Mandatory)][string]$Tag,
    [int]$Depth = 16,
    [int]$HashMb = 64,
    [int]$MaxSeconds = 1200,
    [double]$MaxCpu = 15,
    [int]$MinFreeMiB = 4096
)
# Host preflight (30 one second samples), then one resumable chunk of the full reference labelling at the lowest priority.
$ErrorActionPreference = 'Stop'
$samples = Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 30
$cpu = ($samples | ForEach-Object { $_.CounterSamples[0].CookedValue } | Measure-Object -Average).Average
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
$pre = [ordered]@{ chunk = $Tag; cpu_mean_percent = [math]::Round($cpu, 1); free_mib = $free; max_cpu = $MaxCpu; min_free_mib = $MinFreeMiB }
$pre | ConvertTo-Json | Set-Content (Join-Path $RunDir ("out\preflight-$Tag.json"))
$pre | ConvertTo-Json -Compress
if ($cpu -gt $MaxCpu -or $free -lt $MinFreeMiB) { Write-Output 'PREFLIGHT FAILED'; exit 3 }
$args = @((Join-Path $RunDir 'bin\reference_label_audit.py'), 'label', (Join-Path $RunDir 'out\sample.tsv'),
          (Join-Path $RunDir 'out\labels.tsv'), '--engine', $Engine, '--depth', $Depth, '--hash', $HashMb,
          '--max-seconds', $MaxSeconds)
$p = Start-Process -FilePath $Python -ArgumentList $args -PassThru -NoNewWindow -RedirectStandardOutput (Join-Path $RunDir ("out\label-$Tag.stdout.txt")) -RedirectStandardError (Join-Path $RunDir ("out\label-$Tag.stderr.txt"))
$p.PriorityClass = 'Idle'
$p.WaitForExit()
Write-Output "label exit $($p.ExitCode)"
exit $p.ExitCode
