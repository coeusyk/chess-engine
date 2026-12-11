<#
.SYNOPSIS
  One guarded native run for the bucket width qualification (perf/tt-four-way-bucket).
.DESCRIPTION
  tools/ReleaseComparisonHarness.java and tools/TtWarmTableDriver.java have no host gate of their own, so this wraps
  one java command with the checks of tools/native-bench-pairs.ps1 and the records that the qualification asks for:
    - refuses to start when Rocket League is running, when the mean host CPU over a 30 s sample is above MaxCpuPercent,
      or when free physical memory is below MinFreeMiB (the established native benchmark floor, 4096)
    - samples host free memory every PollSeconds during the run and stores the minimum
    - checks Rocket League again during and after the run, and marks the run as discard when it was running
    - stores the exact java command line, the exit code, the preflight reading and the SHA-256 of every argument that
      names a file in OutDir, in <Name>.meta.json beside <Name>.out (stdout) and <Name>.err (stderr)
  The java command is the Windows java of the session (the first java on the PATH), and java-version.txt in OutDir
  holds its version. JavaArgs is one string of space separated arguments (none may contain a space), relative paths
  are resolved against OutDir, which is also the working directory.
.PARAMETER Name      Base name of the three output files in OutDir. A name already recorded is refused.
.PARAMETER OutDir    The run folder.
.PARAMETER JavaArgs  Everything that follows `java`, as it would be typed.
#>
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [Parameter(Mandatory = $true)][string]$JavaArgs,
    [double]$MaxCpuPercent = 15,
    [int]$MinFreeMiB = 4096,
    [int]$PollSeconds = 5
)
$ErrorActionPreference = 'Stop'
function Test-RocketLeague { @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match 'RocketLeague' }).Count -gt 0 }
function Get-FreeMiB { [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024) }

$dir = (Resolve-Path $OutDir).Path
$metaPath = Join-Path $dir "$Name.meta.json"
if (Test-Path $metaPath) { throw "$Name is already recorded in $dir" }
if (Test-RocketLeague) { throw 'Rocket League is running: the formal measurement is held' }

$cpuSamples = 1..6 | ForEach-Object {
    (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue
    Start-Sleep -Seconds 5
}
$cpuMean = ($cpuSamples | Measure-Object -Average).Average
$freeStart = Get-FreeMiB
$pre = [ordered]@{ cpu_mean_percent = [math]::Round($cpuMean, 1); free_mib = $freeStart; max_cpu = $MaxCpuPercent; min_free_mib = $MinFreeMiB }
if ($cpuMean -gt $MaxCpuPercent -or $freeStart -lt $MinFreeMiB) { throw "Preflight failed: $($pre | ConvertTo-Json -Compress)" }

$javaArgList = @($JavaArgs -split ' ' | Where-Object { $_ })
$inputs = [ordered]@{}
foreach ($a in $javaArgList) {
    $p = Join-Path $dir $a
    if (Test-Path -PathType Leaf $p) { $inputs[$a] = (Get-FileHash $p -Algorithm SHA256).Hash.ToLower() }
}
$versionFile = Join-Path $dir 'java-version.txt'
if (-not (Test-Path $versionFile)) {
    $ErrorActionPreference = 'Continue'
    (& java -version 2>&1 | ForEach-Object { $_.ToString() }) | Set-Content $versionFile
    $ErrorActionPreference = 'Stop'
}

$start = (Get-Date).ToUniversalTime().ToString('o')
$proc = Start-Process -FilePath java -ArgumentList $javaArgList -WorkingDirectory $dir `
    -RedirectStandardOutput (Join-Path $dir "$Name.out") -RedirectStandardError (Join-Path $dir "$Name.err") `
    -PassThru -NoNewWindow
$minFree = $freeStart
$polls = 0
$rocketDuring = $false
while (-not $proc.HasExited) {
    Start-Sleep -Seconds $PollSeconds
    $f = Get-FreeMiB
    if ($f -lt $minFree) { $minFree = $f }
    if (Test-RocketLeague) { $rocketDuring = $true }
    $polls++
}
$proc.WaitForExit()
$end = (Get-Date).ToUniversalTime().ToString('o')
$rocketAfter = Test-RocketLeague

$meta = [ordered]@{
    name = $Name
    command = 'java ' + ($javaArgList -join ' ')
    working_directory = 'the run folder'
    start_utc = $start
    end_utc = $end
    exit_code = $proc.ExitCode
    preflight = $pre
    host_free_mib_min_during_run = $minFree
    polls = $polls
    poll_seconds = $PollSeconds
    rocket_league_before = $false
    rocket_league_during = $rocketDuring
    rocket_league_after = $rocketAfter
    discard = ($rocketDuring -or $rocketAfter)
    input_sha256 = $inputs
}
$meta | ConvertTo-Json -Depth 5 | Set-Content $metaPath
Write-Output ($meta | ConvertTo-Json -Depth 5 -Compress)
