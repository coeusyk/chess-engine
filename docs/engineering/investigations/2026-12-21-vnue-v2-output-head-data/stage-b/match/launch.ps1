# The prepared match of stage B: s_screlu_ob8 (NEW) against s512_base (OLD), both on the engine under test.
# Run from the folder that holds tools/, on a Windows drive, with VEX_STAGEB_DIR, JAVA and CUTECHESS set.
#   launch.ps1 -Prepare   writes arguments.json and plays nothing
#   launch.ps1            plays the match, and refuses when the arguments differ from arguments.json
# The match needs the owner's explicit word. This file is not that word.
param([switch]$Prepare)
$q = $env:VEX_STAGEB_DIR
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
    New = "$q\engine-under-test.jar"; Old = "$q\engine-under-test.jar"; Tag = 'vnue2-screlu-ob8'
    Elo0 = 0; Elo1 = 10; BonferroniM = 1; MaxGames = 10000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 2026122103
    NewEngineDir = $q; OldEngineDir = $q
    NewOptions = $common + "EvalFile=$q\s_screlu_ob8.nnue"
    OldOptions = $common + "EvalFile=$q\s512_base.nnue"
    NewNnueUuid = 's_screlu_ob8'; NewNnueSha256 = '37e38957bbe71bda1b5dd951d81e4586e2941b7b9d3189770c8071048135827d'
    OldNnueUuid = 's512_base'; OldNnueSha256 = '177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07'
    LogPath = "$q\match\match.log"; PgnPath = "$q\match\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$q\match\arguments.json" }
else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$q\match\arguments.json" }
exit $LASTEXITCODE
