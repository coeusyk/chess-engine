<#
.SYNOPSIS
  Memory of one jar under named variants, native Windows. mem-series.ps1 of 2026-12-19 with one addition: peak_bytes, because a limit is not judged on a rounded figure.
.DESCRIPTION
  Each variant names the JVM arguments, the UCI commands sent before `position startpos`, and the `go` command. A fresh
  process is started per run exactly as native-startup-memory.ps1 starts it (stderr not redirected), and while it
  searches its working set and private bytes are sampled every SampleMs. At `bestmove` the peak working set is read,
  as in the registered script, then `quit` is sent and any further output is kept for variants with keep_output.
  Variants rotate order every round. The token {run} in a JVM argument becomes "<variant>-r<round>".
.EXAMPLE
  pwsh mem-series.ps1 -Variants e1.json -OutFile out/e1.json -Rounds 5
#>
param(
    [Parameter(Mandatory = $true)][string]$Variants,
    [Parameter(Mandatory = $true)][string]$OutFile,
    [string]$Java = 'java',
    [int]$Rounds = 5,
    [int]$SampleMs = 100,
    [int]$TimeoutSeconds = 120
)
$ErrorActionPreference = 'Stop'
$vs = Get-Content $Variants -Raw | ConvertFrom-Json

function Invoke-Variant($v, [string]$run) {
    $psi = [Diagnostics.ProcessStartInfo]::new($Java)
    foreach ($a in $v.jvm) { $psi.ArgumentList.Add($a.Replace('{run}', $run)) }
    $psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true
    $psi.UseShellExecute = $false
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $p = [Diagnostics.Process]::Start($psi)
    foreach ($c in @($v.commands) + @('position startpos', $v.go)) { if ($c) { $p.StandardInput.WriteLine($c) } }
    $p.StandardInput.Flush()
    $samples = [Collections.Generic.List[object]]::new()
    $found = $false
    $read = $p.StandardOutput.ReadLineAsync()
    while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        if ($read.Wait($SampleMs)) {
            if ($null -eq $read.Result) { break }
            if ($read.Result.StartsWith('bestmove')) { $found = $true; break }
            $read = $p.StandardOutput.ReadLineAsync()
            continue
        }
        $p.Refresh()
        $samples.Add(@($clock.ElapsedMilliseconds, [math]::Round($p.WorkingSet64 / 1MB, 1), [math]::Round($p.PrivateMemorySize64 / 1MB, 1)))
    }
    $ms = $clock.ElapsedMilliseconds
    if (-not $found) { $p.Kill(); throw "no bestmove within $TimeoutSeconds s for $run" }
    $p.Refresh()
    $peakBytes = $p.PeakWorkingSet64; $peak = [math]::Round($peakBytes / 1MB, 1)
    $ws = [math]::Round($p.WorkingSet64 / 1MB, 1)
    $priv = [math]::Round($p.PrivateMemorySize64 / 1MB, 1)
    $p.StandardInput.WriteLine('quit'); $p.StandardInput.Flush()
    $rest = $p.StandardOutput.ReadToEndAsync()
    if (-not $p.WaitForExit(20000)) { $p.Kill(); throw "the engine did not quit within 20 s ($run)" }
    if ($p.ExitCode -ne 0) { throw "the engine exited with status $($p.ExitCode) ($run)" }
    $out = if ($v.keep_output) { $rest.Result } else { $null }
    return [pscustomobject]@{ ms = $ms; peak_bytes = $peakBytes; peak_mib = $peak; ws_end_mib = $ws; private_end_mib = $priv; samples = $samples; output = $out }
}

function Median([double[]]$x) { $s = $x | Sort-Object; $n = $s.Count; if ($n % 2) { $s[[int](($n - 1) / 2)] } else { ($s[$n / 2 - 1] + $s[$n / 2]) / 2 } }

$records = @()
for ($round = 1; $round -le $Rounds; $round++) {
    $k = ($round - 1) % $vs.Count
    $order = @($vs[$k..($vs.Count - 1)]) + @(if ($k -gt 0) { $vs[0..($k - 1)] })
    foreach ($v in $order) {
        $r = Invoke-Variant $v "$($v.name)-r$round"
        $records += [pscustomobject]@{ round = $round; variant = $v.name; ms = $r.ms; peak_bytes = $r.peak_bytes; peak_mib = $r.peak_mib;
            ws_end_mib = $r.ws_end_mib; private_end_mib = $r.private_end_mib; samples = $r.samples; output = $r.output }
        Write-Host "$round $($v.name) ms=$($r.ms) peak=$($r.peak_mib) ws_end=$($r.ws_end_mib) private_end=$($r.private_end_mib)"
    }
}
$summary = [ordered]@{ jar_sha256 = $null; rounds = $Rounds }
foreach ($v in $vs) {
    $mine = $records | Where-Object { $_.variant -eq $v.name }
    $summary["$($v.name)_peak_mib_median"] = Median ($mine | ForEach-Object peak_mib)
    $summary["$($v.name)_ms_median"] = Median ($mine | ForEach-Object ms)
}
$jar = @($vs[0].jvm | Where-Object { $_ -like '*.jar' })[0]
if ($jar) { $summary.jar_sha256 = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLower() }
[ordered]@{ summary = $summary; variants = $vs; records = $records } | ConvertTo-Json -Depth 6 | Set-Content $OutFile
$summary | ConvertTo-Json
