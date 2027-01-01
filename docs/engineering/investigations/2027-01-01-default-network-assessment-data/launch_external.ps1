# One block of the external campaign: one configuration of the released jar against one opponent, on a frozen opening file played from its first line on.
# REGISTERED, NOT AUTHORIZED: it needs the owner's explicit word. run_match.sh starts it from the repo folder.
#   VEX_RUN_DIR, VEX_MATCH_NAME (a block of matches.py, with -2 for the repetition of a void one), JAVA, CUTECHESS, VEX_PYTHON_WIN and VEX_EXTERNAL_ENGINES set
#   launch_external.ps1 -Prepare   writes arguments.json and prepared.json and plays nothing
# tools/external_match.py checks the jar, the opponent and the network against their pins. This file adds the book pin and holds the arguments to arguments.json.
param([switch]$Prepare)
$ErrorActionPreference = 'Stop'
$q = $env:VEX_RUN_DIR; $name = $env:VEX_MATCH_NAME; $m = "$q\$name"; $py = $env:VEX_PYTHON_WIN
$data = 'docs\engineering\investigations\2027-01-01-default-network-assessment-data'
$line = & $py "$data\matches.py" blocks with | Where-Object { ($_ -split ' ')[0] -eq ($name -replace '-2$', '') }
if (-not $line) { Write-Host "REFUSED: $name is not a registered block"; exit 2 }
$null, $vexProfile, $opponent, $games, $file = $line -split ' '
$want = (Get-Content "$data\openings.json" -Raw | ConvertFrom-Json).files.$file.sha256
$actual = (Get-FileHash -LiteralPath "$q\openings\$file" -Algorithm SHA256).Hash
if ($actual -ne $want) { Write-Host "REFUSED: $file has SHA-256 $actual"; exit 2 }
if ((Get-FileHash -LiteralPath $env:CUTECHESS -Algorithm SHA256).Hash -ne '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e') { Write-Host 'REFUSED: not the pinned Cute Chess'; exit 2 }
# The seed is recorded and has no effect on a file that is played in its own order.
$common = @('--engine', $opponent, '--vex', "$q\new.jar", '--vex-profile', $vexProfile, '--games', $games, '--seed', '2027010103', '--openings-file', "$q\openings\$file",
    '--opening-order', 'sequential', '--log-path', "$m\match.log", '--pgn-path', "$m\match.pgn")
if ($Prepare) {
    & $py tools/external_match.py @common --prepare-only --argument-manifest-path "$m\arguments.json" --provenance-path "$m\prepared.json"
    exit $LASTEXITCODE
}
& $py tools/external_match.py @common --prepare-only --argument-manifest-path "$m\arguments-now.json" --provenance-path "$m\prepared-now.json"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if ((Get-FileHash -LiteralPath "$m\arguments-now.json" -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath "$m\arguments.json" -Algorithm SHA256).Hash) { Write-Host 'REFUSED: the arguments are not the prepared ones'; exit 2 }
& $py tools/external_match.py @common --provenance-path "$m\provenance.json"
exit $LASTEXITCODE
