<#
.SYNOPSIS
  Start-up time and peak memory of one jar with each evaluator, native Windows.
.DESCRIPTION
  Start-up: a fresh process gets the evaluator options, `position startpos` and `go depth 1`, and the time from process
  start to the first `bestmove` is taken. The network loads at the first `go`, so this includes it. Memory: a fresh process
  searches the start position to depth 13 at one thread and Hash 64, and its peak working set is read before `quit`.
  The two evaluators alternate in order every round. Writes one JSON file with every run and the medians.
.EXAMPLE
  pwsh native-startup-memory.ps1 -Jar vex.jar -Java C:\Tools\Java\zulu-21\bin\java.exe -OutFile startup-memory.json
#>
param(
    [Parameter(Mandatory = $true)][string]$Jar,
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Java = 'java',
    [int]$Runs = 10,
    [int]$MemoryRuns = 3,
    [int]$TimeoutSeconds = 120
)
$ErrorActionPreference = 'Stop'
$evaluators = [ordered]@{ classical = @(); nnue = @('setoption name EvalType value NNUE') }

function Invoke-Engine([string[]]$Commands, [string]$Go) {
    $psi = [Diagnostics.ProcessStartInfo]::new($Java)
    foreach ($a in @('--add-modules', 'jdk.incubator.vector', '-jar', $Jar)) { $psi.ArgumentList.Add($a) }
    # stderr is not redirected, so an unread pipe can never fill and stall the engine.
    $psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true
    $psi.UseShellExecute = $false
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $p = [Diagnostics.Process]::Start($psi)
    foreach ($c in $Commands + @('position startpos', $Go)) { $p.StandardInput.WriteLine($c) }
    $p.StandardInput.Flush()
    # Every read has a deadline, and a sample counts only when the engine answered with bestmove and then quit cleanly.
    $found = $false
    while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        $read = $p.StandardOutput.ReadLineAsync()
        if (-not $read.Wait([int][math]::Max(1, ($TimeoutSeconds - $clock.Elapsed.TotalSeconds) * 1000))) { break }
        if ($null -eq $read.Result) { break }
        if ($read.Result.StartsWith('bestmove')) { $found = $true; break }
    }
    $ms = $clock.ElapsedMilliseconds
    if (-not $found) { $p.Kill(); throw "no bestmove within $TimeoutSeconds s for '$($Commands -join '; ')' and '$Go'" }
    $p.Refresh()
    $peak = [math]::Round($p.PeakWorkingSet64 / 1MB, 1)
    $p.StandardInput.WriteLine('quit'); $p.StandardInput.Flush()
    if (-not $p.WaitForExit(10000)) { $p.Kill(); throw "the engine did not quit within 10 s" }
    if ($p.ExitCode -ne 0) { throw "the engine exited with status $($p.ExitCode)" }
    return [pscustomobject]@{ ms = $ms; peak_mib = $peak }
}

function Median([double[]]$x) { $s = $x | Sort-Object; $n = $s.Count; if ($n % 2) { $s[[int](($n - 1) / 2)] } else { ($s[$n / 2 - 1] + $s[$n / 2]) / 2 } }

$records = @()
for ($round = 1; $round -le $Runs; $round++) {
    $order = if ($round % 2) { @('classical', 'nnue') } else { @('nnue', 'classical') }
    foreach ($e in $order) {
        $r = Invoke-Engine $evaluators[$e] 'go depth 1'
        $records += [pscustomobject]@{ kind = 'startup'; round = $round; evaluator = $e; ms = $r.ms; peak_mib = $r.peak_mib }
    }
}
for ($round = 1; $round -le $MemoryRuns; $round++) {
    $order = if ($round % 2) { @('classical', 'nnue') } else { @('nnue', 'classical') }
    foreach ($e in $order) {
        $r = Invoke-Engine $evaluators[$e] 'go depth 13'
        $records += [pscustomobject]@{ kind = 'memory'; round = $round; evaluator = $e; ms = $r.ms; peak_mib = $r.peak_mib }
    }
}
$summary = [ordered]@{ jar_sha256 = (Get-FileHash $Jar -Algorithm SHA256).Hash.ToLower(); runs = $Runs; memory_runs = $MemoryRuns }
foreach ($e in $evaluators.Keys) {
    $summary["startup_ms_median_$e"] = Median ($records | Where-Object { $_.kind -eq 'startup' -and $_.evaluator -eq $e } | ForEach-Object ms)
    $summary["peak_mib_median_$e"] = Median ($records | Where-Object { $_.kind -eq 'memory' -and $_.evaluator -eq $e } | ForEach-Object peak_mib)
}
[ordered]@{ summary = $summary; records = $records } | ConvertTo-Json -Depth 4 | Set-Content $OutFile
$summary | ConvertTo-Json
