# run.ps1   The complete measurement of #601 with the clock reserve (748e67d4), on native Windows. Same script, games, seeds and settings as for #603.
# no_increment.py is the script of the first measurement, unchanged. 10+0 with 24 games and 60+0 with 18, 200 moves a side at most, six at a
# time, lag 0, 10 and 20 ms. Classical first, as in the first measurement, then Empyrean I. Criterion 3 of #601 is about lag 0. It counts time only.
# -Until HH:mm   a setting is not started when it could end after that time (2 minutes for 10+0, 7 for 60+0). Finished settings are skipped,
# so the same command without -Until does what is left.
param([string]$Until = '')
$ErrorActionPreference = 'Stop'
$q = $PSScriptRoot; $env:PATH = "$($env:JAVA)\bin;$env:PATH"; $py = $env:VEX_PYTHON_WIN
$end = if ($Until) { Get-Date $Until } else { [datetime]::MaxValue }
$plan = foreach ($e in 'classical', 'empyrean') { foreach ($s in @(@(10, 24, 0), @(60, 18, 0), @(10, 24, 10), @(10, 24, 20), @(60, 18, 10), @(60, 18, 20))) { , @($e, $s[0], $s[1], $s[2]) } }
foreach ($p in $plan) {
  $e, $base, $games, $lag = $p
  $engine = if ($e -eq 'empyrean') { @('--eval-type', 'NNUE', '--eval-file', "$q\empyrean-1.nnue") } else { @() }
  $out = "$q\$e-${base}s-lag$lag.jsonl"
  if (Test-Path $out) { "== $e $base+0, lag $lag, done before"; continue }
  if ($Until -and (Get-Date).AddMinutes($(if ($base -eq 60) { 7 } else { 2 })) -gt $end) { "== $e $base+0, lag $lag, NOT STARTED, no time left"; continue }
  "== $e $base+0, lag $lag, $(Get-Date -Format HH:mm:ss)"
  & $py -I "$q\no_increment.py" "$q\clock-reserve.jar" "$q\noob_3moves.epd" $out ($base * 1000) 0 $games 200 6 $lag @engine
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
"end $(Get-Date -Format HH:mm:ss)"
