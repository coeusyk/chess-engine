<#
.SYNOPSIS
  Peak working set and private memory at Hash 16 after a depth 13 search, 3 runs per network, native Windows.
.DESCRIPTION
  Parameterized copy of native-startup-memory.ps1 for Empyrean candidate qualification Task 4 (#562).
  Accepts a list of network entries (Name=Path), alternates order across rounds, and records
  PeakWorkingSet64, WorkingSet64, PrivateMemorySize64, and PeakPagedMemorySize64 before `quit`.
#>
param(
    [Parameter(Mandatory = $true)][string]$Jar,
    [Parameter(Mandatory = $true)][string[]]$Networks,
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Java = 'java',
    [int]$HashMB = 16,
    [int]$Depth = 13,
    [int]$Runs = 3,
    [int]$TimeoutSeconds = 180
)
$ErrorActionPreference = 'Stop'

$entries = @()
foreach ($item in $Networks) {
    $parts = $item -split '=', 2
    if ($parts.Count -ne 2 -or -not $parts[0] -or -not $parts[1]) {
        throw "Network entry must be Name=Path, got '$item'"
    }
    if (-not (Test-Path -LiteralPath $parts[1] -PathType Leaf)) {
        throw "Network file not found: $($parts[1])"
    }
    $entries += [pscustomobject]@{ Name = $parts[0]; Path = (Resolve-Path -LiteralPath $parts[1]).Path }
}

function Invoke-Engine([string]$NetPath) {
    $psi = [Diagnostics.ProcessStartInfo]::new($Java)
    foreach ($a in @('--add-modules', 'jdk.incubator.vector', '-jar', $Jar)) { $psi.ArgumentList.Add($a) }
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.UseShellExecute = $false
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $p = [Diagnostics.Process]::Start($psi)
    $cmds = @(
        'uci',
        "setoption name Hash value $HashMB",
        'setoption name Threads value 1',
        'setoption name EvalType value NNUE',
        "setoption name EvalFile value $NetPath",
        'setoption name StrictNnue value true',
        'isready',
        'position startpos',
        "go depth $Depth"
    )
    foreach ($c in $cmds) { $p.StandardInput.WriteLine($c) }
    $p.StandardInput.Flush()
    $found = $false
    while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        $read = $p.StandardOutput.ReadLineAsync()
        if (-not $read.Wait([int][math]::Max(1, ($TimeoutSeconds - $clock.Elapsed.TotalSeconds) * 1000))) { break }
        if ($null -eq $read.Result) { break }
        if ($read.Result.StartsWith('bestmove')) { $found = $true; break }
    }
    $ms = $clock.ElapsedMilliseconds
    if (-not $found) { $p.Kill(); throw "no bestmove within $TimeoutSeconds s for '$NetPath'" }
    $p.Refresh()
    $peakWs = [math]::Round($p.PeakWorkingSet64 / 1MB, 2)
    $ws = [math]::Round($p.WorkingSet64 / 1MB, 2)
    $priv = [math]::Round($p.PrivateMemorySize64 / 1MB, 2)
    $peakPriv = [math]::Round($p.PeakPagedMemorySize64 / 1MB, 2)
    $p.StandardInput.WriteLine('quit')
    $p.StandardInput.Flush()
    if (-not $p.WaitForExit(10000)) { $p.Kill(); throw "the engine did not quit within 10 s" }
    if ($p.ExitCode -ne 0) { throw "the engine exited with status $($p.ExitCode)" }
    return [pscustomobject]@{
        ms = $ms
        peak_working_set_mib = $peakWs
        working_set_mib = $ws
        private_mib = $priv
        peak_private_mib = $peakPriv
    }
}

function Median([double[]]$x) {
    $s = $x | Sort-Object
    $n = $s.Count
    if ($n % 2) { $s[[int](($n - 1) / 2)] } else { ($s[$n / 2 - 1] + $s[$n / 2]) / 2 }
}

$records = @()
for ($round = 1; $round -le $Runs; $round++) {
    $order = if ($round % 2) { $entries } else { @($entries[($entries.Count - 1)..0]) }
    foreach ($e in $order) {
        $r = Invoke-Engine $e.Path
        $records += [pscustomobject]@{
            round = $round
            network = $e.Name
            ms = $r.ms
            peak_working_set_mib = $r.peak_working_set_mib
            working_set_mib = $r.working_set_mib
            private_mib = $r.private_mib
            peak_private_mib = $r.peak_private_mib
        }
    }
}

$byNet = [ordered]@{}
foreach ($e in $entries) {
    $rows = $records | Where-Object { $_.network -eq $e.Name }
    $byNet[$e.Name] = [ordered]@{
        sha256 = (Get-FileHash -LiteralPath $e.Path -Algorithm SHA256).Hash.ToLower()
        peak_working_set_mib_median = Median ($rows | ForEach-Object peak_working_set_mib)
        peak_working_set_mib_min = ($rows | Measure-Object peak_working_set_mib -Minimum).Minimum
        peak_working_set_mib_max = ($rows | Measure-Object peak_working_set_mib -Maximum).Maximum
        private_mib_median = Median ($rows | ForEach-Object private_mib)
        private_mib_min = ($rows | Measure-Object private_mib -Minimum).Minimum
        private_mib_max = ($rows | Measure-Object private_mib -Maximum).Maximum
        peak_private_mib_median = Median ($rows | ForEach-Object peak_private_mib)
        ms_median = Median ($rows | ForEach-Object ms)
    }
}

$out = [ordered]@{
    jar_sha256 = (Get-FileHash -LiteralPath $Jar -Algorithm SHA256).Hash.ToLower()
    hash_mb = $HashMB
    depth = $Depth
    runs = $Runs
    summary = $byNet
    records = $records
}
$out | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $OutFile -Encoding UTF8
$byNet | ConvertTo-Json -Depth 4
