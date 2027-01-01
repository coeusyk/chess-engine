# Match A, B or C of the qualification of v0.10.0: the release candidate (NEW) against v0.9.0 (OLD), a fixed number of games, no -sprt group.
# REGISTERED, NOT AUTHORIZED. Each match needs the owner's explicit word, and this file is not that word.
# launch.ps1 of 2026-12-29-draw-rules-candidate-data, changed in jars, evaluator, games, control and seed. It lies in A/, B/ or C/ of the run folder of
# prepare_run.sh, and the name of its folder selects the match. VEX_MATCH_DIR, JAVA, CUTECHESS and VEX_PYTHON_WIN must be set. Run from the repo folder.
#   launch.ps1 -Prepare   writes arguments.json and prepared.json and plays nothing
#   launch.ps1            plays the match, and refuses when anything differs from the two files
param([switch]$Prepare)
$ErrorActionPreference = 'Stop'
$q = $env:VEX_MATCH_DIR; $name = Split-Path $PSScriptRoot -Leaf; $m = "$q\$name"; $py = $env:VEX_PYTHON_WIN
$registered = @{
    A = @{ games = '2000'; tc = '5+0.05'; seed = '20261281'; evaluator = @('EvalType=Classical') }
    B = @{ games = '1000'; tc = '20+0.2'; seed = '20261282'; evaluator = @('EvalType=Classical') }
    C = @{ games = '2000'; tc = '5+0.05'; seed = '20261283'; evaluator = @('EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue") }
}
$match = $registered[$name]
if (-not $match) { Write-Host "REFUSED: $name is not a registered match"; exit 2 }
$pinned = [ordered]@{
    "$q\new.jar"           = '11f10351c983d075ac95b5498c62b3393fdb6629e648ebc8dd31f5caa6d0adbc'
    "$q\old.jar"           = 'edd825ba7827470695da19cb1c471117a94dfaa6977ff4ba38546df26d565526'
    "$q\empyrean-1.nnue"   = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
    "$q\noob_3moves.epd"   = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
    $env:CUTECHESS         = '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e'
}
foreach ($file in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    if ($actual -ne $pinned[$file]) { Write-Host "REFUSED: $(Split-Path $file -Leaf) has SHA-256 $actual"; exit 2 }
}
if ((Test-Path "$m\match.pgn") -or (Test-Path "$m\match.log")) { Write-Host 'REFUSED: this match was run already'; exit 3 }
$common = @('--new', "$q\new.jar", '--old', "$q\old.jar", '--games', $match.games, '--seed', $match.seed,
    '--tc', $match.tc, '--concurrency', '6', '--engine-threads', '1', '--openings-file', "$q\noob_3moves.epd", '--opening-order', 'random',
    '--resign-twosided',
    '--log-path', "$m\match.log", '--pgn-path', "$m\match.pgn")
foreach ($o in @('Hash=16', 'PawnHashSize=1') + $match.evaluator + @('MultiPV=1', 'Contempt=0', 'OwnBook=false', 'SyzygyOnline=false')) {
    $common += '--new-option', $o, '--old-option', $o
}
if ($name -eq 'C') {
    # Both sides are checked for this network before the first game, and the file again after the last one.
    $net = $pinned["$q\empyrean-1.nnue"]
    $common += '--new-nnue-uuid', 'vex-own-1', '--new-nnue-sha256', $net, '--old-nnue-uuid', 'vex-own-1', '--old-nnue-sha256', $net
}
if ($Prepare) {
    & $py tools/fixed_count_match.py @common --prepare-only --argument-manifest-path "$m\arguments.json" --provenance-path "$m\prepared.json"
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $a = (Get-Content "$m\arguments.json" -Raw | ConvertFrom-Json).Arguments
    if ($a -contains '-sprt') { Write-Host 'REFUSED: a fixed count has no -sprt group'; exit 2 }
    foreach ($want in '-resign movecount=5 score=400 twosided=true', '-draw movenumber=40 movecount=8 score=10', "-games $($match.games)", "-srand $($match.seed)", '-concurrency 6', "tc=$($match.tc)") {
        if (-not ($a -join ' ').Contains($want)) { Write-Host "REFUSED: the arguments lack '$want'"; exit 2 }
    }
    $a -join ' '
    exit 0
}
if (Get-Process cutechess-cli -ErrorAction SilentlyContinue) { Write-Host 'REFUSED: a match is running'; exit 4 }
& $py tools/fixed_count_match.py @common --expected-argument-manifest-path "$m\arguments.json" --expected-provenance-path "$m\prepared.json" --provenance-path "$m\provenance.json"
exit $LASTEXITCODE
