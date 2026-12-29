# Registered checks of the cheaper late move (#601), native Windows, one session. See 2026-12-29-late-move-cost.md.
$ErrorActionPreference = 'Stop'; $q = $PSScriptRoot; $env:PATH = "$($env:JAVA)\bin;$env:PATH"; $py = $env:VEX_PYTHON_WIN
$net = @('--eval-type', 'NNUE', '--eval-file', "$q\empyrean-1.nnue"); $saved = $env:JAVA
"start $(Get-Date -Format o)"
foreach ($e in 'classical', 'empyrean') { & "$q\native-bench-pairs.ps1" -Variants "$q\variants-$e.json" -OutDir "$q\bench-$e" -Pairs 7 -MinFreeMiB 4096 }
$plan = foreach ($e in 'classical', 'empyrean') {
  foreach ($s in @(@(10, 24, 0), @(60, 18, 0), @(10, 24, 10), @(10, 24, 20), @(60, 18, 10), @(60, 18, 20))) { , @('original', 'noob_3moves.epd', $e, $s[0], $s[1], $s[2]) }
  foreach ($s in @(@(10, 48, 0), @(60, 24, 0))) { , @('heldout', 'heldout.epd', $e, $s[0], $s[1], $s[2]) } }
foreach ($p in ($plan | Sort-Object { $_[5] })) {
  $set, $epd, $e, $base, $games, $lag = $p; $engine = if ($e -eq 'empyrean') { $net } else { @() }
  "== $set $e $base+0, lag $lag, $(Get-Date -Format HH:mm:ss)"
  & $py -I "$q\no_increment.py" "$q\candidate.jar" "$q\$epd" "$q\$set-$e-${base}s-lag$lag.jsonl" ($base * 1000) 0 $games 200 6 $lag @engine
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
foreach ($p in @(@('classical', 24, 6), @('empyrean', 24, 6), @('classical', 4, 1), @('empyrean', 4, 1))) {
  $e, $games, $par = $p; $engine = if ($e -eq 'empyrean') { $net } else { @() }
  "== stamps $e parallel $par"
  & $py -I "$q\late_diag.py" "$q\diag-candidate.jar" "$q\noob_3moves.epd" "$q\after-$e-p$par.jsonl" 10000 $games 200 $par 0 @engine
}
"end $(Get-Date -Format o)"
