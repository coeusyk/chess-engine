# Where the time of a late move goes: diag.jar is #603 on develop 8a1e33a5 with stamps. Original games of #601 (offset 0), six at a time as there, then one at a time.
$ErrorActionPreference = 'Stop'; $q = $PSScriptRoot; $env:PATH = "$($env:JAVA)\bin;$env:PATH"; $py = $env:VEX_PYTHON_WIN
$net = @('--eval-type', 'NNUE', '--eval-file', "$q\empyrean-1.nnue")
foreach ($p in @(@('classical', 24, 6), @('empyrean', 24, 6), @('classical', 4, 1), @('empyrean', 4, 1))) {
  $e, $games, $par = $p; $engine = if ($e -eq 'empyrean') { $net } else { @() }
  "== $e games $games parallel $par $(Get-Date -Format HH:mm:ss)"
  & $py -I "$q\late_diag.py" "$q\diag.jar" "$q\noob_3moves.epd" "$q\diag-$e-p$par.jsonl" 10000 $games 200 $par 0 @engine
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
"end $(Get-Date -Format HH:mm:ss)"
