# The prepared first match of the H=512 heads: h512_s8_a (NEW) against s512_base (OLD), both on the qualified engine of stage B.
# The launch.ps1 of stage B with other networks, seed and error rates. run_match.sh starts it and sets VEX_MATCH_DIR, JAVA and CUTECHESS.
#   launch.ps1 -Prepare   writes arguments.json and plays nothing
#   launch.ps1            plays the match, and refuses when the arguments differ from arguments.json
# The match needs the owner's explicit word. This file is not that word.
param([switch]$Prepare)
$q = $env:VEX_MATCH_DIR
# sprt.ps1 checks the two networks against their digests, but the engine and the book only by path.
$pinned = @{
    'engine-under-test.jar' = '4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda'
    'noob_3moves.epd'       = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
}
foreach ($name in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath "$q\$name" -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($actual -ne $pinned[$name]) { Write-Host "REFUSED: $name has SHA-256 $actual"; exit 2 }
}
$common = @('Hash=16', 'EvalType=NNUE', 'StrictNnue=true')
$run = @{
    New = "$q\engine-under-test.jar"; Old = "$q\engine-under-test.jar"; Tag = 'h512-s8-a'
    Elo0 = 0; Elo1 = 10; BonferroniM = 2; MaxGames = 10000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 2026122303
    NewEngineDir = $q; OldEngineDir = $q
    NewOptions = $common + "EvalFile=$q\h512_s8_a.nnue"
    OldOptions = $common + "EvalFile=$q\s512_base.nnue"
    NewNnueUuid = 'h512_s8_a'; NewNnueSha256 = '31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585'
    OldNnueUuid = 's512_base'; OldNnueSha256 = '177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07'
    LogPath = "$q\match-1\match.log"; PgnPath = "$q\match-1\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$q\match-1\arguments.json" }
else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$q\match-1\arguments.json" }
exit $LASTEXITCODE
