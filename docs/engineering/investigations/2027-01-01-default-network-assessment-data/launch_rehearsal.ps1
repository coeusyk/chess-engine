# The three short matches of the rehearsal. NOT AUTHORIZED: they need the owner's explicit word. They test the tooling and say nothing about strength.
#   rehearsal-match   Empyrean I (NEW) against Classical (OLD) on the jar of v0.10.0, 24 games, form of launch_sprt.ps1. It ends by itself. The sides have to differ,
#                     because the check of who played refuses two sides with one network
#   rehearsal-stop    the same with 8,000 games. watch.sh has to end it after 60 seconds
#   rehearsal-block   Empyrean I against Carballo 1.8, 12 games, form of launch_external.ps1
# The openings are rehearsal.epd: twelve positions after one move of each side. The registered book has positions after three moves only, so they share none.
#   VEX_RUN_DIR, VEX_MATCH_NAME, JAVA, CUTECHESS, VEX_PYTHON_WIN and VEX_EXTERNAL_ENGINES set. -Prepare writes arguments.json and plays nothing
param([switch]$Prepare)
$ErrorActionPreference = 'Stop'
$q = $env:VEX_RUN_DIR; $name = $env:VEX_MATCH_NAME; $m = "$q\$name"; $py = $env:VEX_PYTHON_WIN
if (-not (Test-Path "$q\REHEARSAL")) { Write-Host 'REFUSED: this is no rehearsal folder'; exit 2 }
if ((Get-FileHash -LiteralPath $env:CUTECHESS -Algorithm SHA256).Hash -ne '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e') { Write-Host 'REFUSED: not the pinned Cute Chess'; exit 2 }
foreach ($v in 'JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS') { if ([Environment]::GetEnvironmentVariable($v)) { Write-Host "REFUSED: $v is set"; exit 2 } }
if (-not $Prepare -and (Get-Process cutechess* -ErrorAction SilentlyContinue)) { Write-Host 'REFUSED: Cute Chess is running'; exit 4 }
if ($name -eq 'rehearsal-block') {
    $common = @('--engine', 'carballo-1.8', '--vex', "$q\new.jar", '--vex-profile', 'v0.10.0-empyrean-1', '--games', '12', '--seed', '1', '--openings-file', "$q\openings\rehearsal.epd",
        '--opening-order', 'sequential', '--log-path', "$m\match.log", '--pgn-path', "$m\match.pgn")
    if ($Prepare) { & $py tools/external_match.py @common --prepare-only --argument-manifest-path "$m\arguments.json" --provenance-path "$m\prepared.json" }
    else { & $py tools/external_match.py @common --provenance-path "$m\provenance.json" }
    exit $LASTEXITCODE
}
$games = @{ 'rehearsal-match' = 24; 'rehearsal-stop' = 8000 }[$name]
if (-not $games) { Write-Host "REFUSED: $name is not part of the rehearsal"; exit 2 }
$common = @('Hash=16', 'PawnHashSize=1', 'OwnBook=false', 'SyzygyOnline=false')
$run = @{
    New = "$q\new.jar"; Old = "$q\new.jar"; Tag = $name
    Elo0 = 0; Elo1 = 10; Alpha = 0.05; Beta = 0.05; BonferroniM = 1; MaxGames = $games
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\openings\rehearsal.epd"; OpeningOrder = 'random'; Seed = 1
    NewEngineDir = $q; OldEngineDir = $q; NewOptions = $common + @('EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue"); OldOptions = $common + @('EvalType=Classical')
    NewNnueUuid = 'vex-own-1'; NewNnueSha256 = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
    LogPath = "$m\match.log"; PgnPath = "$m\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$m\arguments.json" } else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$m\arguments.json" }
exit $LASTEXITCODE
