# The answer after a fail high (NEW, #609) against the integrated develop ea35fde3 (OLD).
# Bounded screen, 2,000 games, Empyrean I on both sides, no -sprt group, resignation judged by both sides. The owner approved the registered
# screen on 2026-12-29. Registration: docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md on the branch of #609.
# VEX_MATCH_DIR, JAVA, CUTECHESS and VEX_PYTHON_WIN must be set. Run from the repo folder beside the jars.
#   launch.ps1 -Prepare   writes arguments.json and prepared.json and plays nothing
#   launch.ps1            plays the match, and refuses when anything differs from the two files
param([switch]$Prepare)
$ErrorActionPreference = 'Stop'
$q = $env:VEX_MATCH_DIR; $m = "$q\screen"; $py = $env:VEX_PYTHON_WIN
$net = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
$pinned = [ordered]@{
    "$q\fail-high.jar"     = 'd53b03359bdeb89c2b17da3cdc72bfa190f88b99236a798ef477a65473b350d0'
    "$q\develop.jar"       = '8180f4b192bae977bf4b7f2a9a564c15f91232ad89f0a4c991979751cbe5d2ee'
    "$q\empyrean-1.nnue"   = $net
    "$q\noob_3moves.epd"   = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
    $env:CUTECHESS         = '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e'
}
foreach ($file in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    if ($actual -ne $pinned[$file]) { Write-Host "REFUSED: $(Split-Path $file -Leaf) has SHA-256 $actual"; exit 2 }
}
if ((Test-Path "$m\match.pgn") -or (Test-Path "$m\match.log")) { Write-Host 'REFUSED: this match was run already'; exit 3 }
$common = @('--new', "$q\fail-high.jar", '--old', "$q\develop.jar", '--games', '2000', '--seed', '20261241',
    '--tc', '5+0.05', '--concurrency', '6', '--engine-threads', '1', '--openings-file', "$q\noob_3moves.epd", '--opening-order', 'random',
    '--resign-twosided', '--new-nnue-uuid', 'vex-own-1', '--new-nnue-sha256', $net, '--old-nnue-uuid', 'vex-own-1', '--old-nnue-sha256', $net,
    '--log-path', "$m\match.log", '--pgn-path', "$m\match.pgn")
foreach ($o in 'Hash=16', 'PawnHashSize=1', 'EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue", 'MultiPV=1', 'Contempt=0', 'OwnBook=false', 'SyzygyOnline=false') {
    $common += '--new-option', $o, '--old-option', $o
}
if ($Prepare) {
    & $py tools/fixed_count_match.py @common --prepare-only --argument-manifest-path "$m\arguments.json" --provenance-path "$m\prepared.json"
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $a = (Get-Content "$m\arguments.json" -Raw | ConvertFrom-Json).Arguments
    if ($a -contains '-sprt') { Write-Host 'REFUSED: a screen has no -sprt group'; exit 2 }
    foreach ($want in '-resign movecount=5 score=400 twosided=true', '-draw movenumber=40 movecount=8 score=10', '-games 2000', '-srand 20261241', '-concurrency 6') {
        if (-not ($a -join ' ').Contains($want)) { Write-Host "REFUSED: the arguments lack '$want'"; exit 2 }
    }
    $a -join ' '
    exit 0
}
if (Get-Process cutechess-cli -ErrorAction SilentlyContinue) { Write-Host 'REFUSED: a match is running'; exit 4 }
& $py tools/fixed_count_match.py @common --expected-argument-manifest-path "$m\arguments.json" --expected-provenance-path "$m\prepared.json" --provenance-path "$m\provenance.json"
exit $LASTEXITCODE
