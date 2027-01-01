# The match of h512_s8_a (NEW) against Empyrean I (OLD) on the released jar of v0.10.0. REGISTERED, NOT AUTHORIZED: it needs the owner's explicit word.
# launch.ps1 of 2026-12-22 (match 1 of the output heads) with other files, seed, error rates and cap. run_match.sh starts it from the repo folder.
#   VEX_RUN_DIR, VEX_MATCH_NAME (sprt, or sprt-2 after a void match), JAVA and CUTECHESS set
#   launch_sprt.ps1 -Prepare   writes arguments.json and plays nothing
#   launch_sprt.ps1            plays the match, and refuses when the arguments differ from arguments.json
param([switch]$Prepare)
$ErrorActionPreference = 'Stop'
$q = $env:VEX_RUN_DIR; $name = $env:VEX_MATCH_NAME; $m = "$q\$name"
$seed = @{ 'sprt' = 2027010101; 'sprt-2' = 2027010102 }[$name]
if (-not $seed) { Write-Host "REFUSED: $name is not a registered match"; exit 2 }
# sprt.ps1 checks the two networks against their digests, but the engine and the book only by path.
$pinned = @{
    "$q\new.jar"          = 'c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c'
    "$q\noob_3moves.epd"  = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
    $env:CUTECHESS        = '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e'
}
foreach ($file in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    if ($actual -ne $pinned[$file]) { Write-Host "REFUSED: $(Split-Path $file -Leaf) has SHA-256 $actual"; exit 2 }
}
foreach ($v in 'JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS') { if ([Environment]::GetEnvironmentVariable($v)) { Write-Host "REFUSED: $v is set"; exit 2 } }
$common = @('Hash=16', 'PawnHashSize=1', 'EvalType=NNUE', 'StrictNnue=true', 'OwnBook=false', 'SyzygyOnline=false')
$run = @{
    New = "$q\new.jar"; Old = "$q\new.jar"; Tag = 'h512-against-empyrean'
    Elo0 = 0; Elo1 = 10; Alpha = 0.05; Beta = 0.05; BonferroniM = 1; MaxGames = 8000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = $seed
    NewEngineDir = $q; OldEngineDir = $q
    NewOptions = $common + "EvalFile=$q\h512_s8_a.nnue"
    OldOptions = $common + "EvalFile=$q\empyrean-1.nnue"
    NewNnueUuid = 'h512_s8_a'; NewNnueSha256 = '31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585'
    OldNnueUuid = 'vex-own-1'; OldNnueSha256 = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
    LogPath = "$m\match.log"; PgnPath = "$m\match.pgn"
}
if ($Prepare) {
    .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$m\arguments.json"
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $a = (Get-Content "$m\arguments.json" -Raw | ConvertFrom-Json).Arguments -join ' '
    foreach ($want in '-sprt elo0=0 elo1=10 alpha=0.05 beta=0.05', '-games 8000', "-srand $seed", '-concurrency 6', 'tc=5+0.05', '-repeat', '-resign movecount=5 score=400 twosided=true', '-draw movenumber=40 movecount=8 score=10') {
        if (-not $a.Contains($want)) { Write-Host "REFUSED: the arguments lack '$want'"; exit 2 }
    }
    exit 0
}
if (Get-Process cutechess* -ErrorAction SilentlyContinue) { Write-Host 'REFUSED: Cute Chess is running'; exit 4 }
.\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$m\arguments.json"
exit $LASTEXITCODE
