# Reduction at PV and expected cut nodes (NEW) against develop 63c497ad (OLD): gain test with Empyrean I, bounds [0, 10]
# Registration: docs/engineering/investigations/2026-12-26-node-type-depth-reduction.md. VEX_MATCH_DIR, JAVA and CUTECHESS must be set.
#   launch.ps1 -Prepare   writes arguments.json and plays nothing
#   launch.ps1            plays the match, and refuses when the arguments differ from arguments.json
# The match needs the owner's explicit word. This file is not that word.
param([switch]$Prepare)
$q = $env:VEX_MATCH_DIR
$pinned = @{
    'node-type.jar'        = '5bdcefa5a0c3b041c6f20ff24fc56e6c6803b47cd721b522784ac2d72c348b92'
    'develop-63c497ad.jar' = 'cfd8e2ffca73b512847179a8b403b2c970fc1689c03c34400ac68b70844e9838'
    'noob_3moves.epd'      = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
}
foreach ($name in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath "$q\$name" -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($actual -ne $pinned[$name]) { Write-Host "REFUSED: $name has SHA-256 $actual"; exit 2 }
}
$run = @{
    New = "$q\node-type.jar"; Old = "$q\develop-63c497ad.jar"; Tag = 'node-type-gain'
    Elo0 = 0; Elo1 = 10; Alpha = 0.05; Beta = 0.05; MaxGames = 8000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 20261239
    NewEngineDir = $q; OldEngineDir = $q
    NewOptions = @('Hash=16', 'EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue")
    OldOptions = @('Hash=16', 'EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue")
    NewNnueUuid = 'vex-own-1'; NewNnueSha256 = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
    OldNnueUuid = 'vex-own-1'; OldNnueSha256 = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
    LogPath = "$q\gain\match.log"; PgnPath = "$q\gain\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$q\gain\arguments.json" }
else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$q\gain\arguments.json" }
exit $LASTEXITCODE
