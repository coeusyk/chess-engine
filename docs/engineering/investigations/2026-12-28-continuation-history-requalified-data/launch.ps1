# Continuation history on develop a417664c (NEW, #602, code commit 741f1e60) against develop a417664c (OLD): gain test with Empyrean I, bounds [0, 10]
# PROPOSED, NOT REGISTERED AND NOT AUTHORIZED. The match needs the owner's explicit word. This file is not that word.
# Protocol: docs/engineering/search-development.md. VEX_MATCH_DIR, JAVA and CUTECHESS must be set.
#   launch.ps1 -Prepare   writes arguments.json and plays nothing
#   launch.ps1            plays the match, and refuses when the arguments differ from arguments.json
param([switch]$Prepare)
$q = $env:VEX_MATCH_DIR
$pinned = @{
    'continuation-history-741f1e60.jar' = 'f69787201848fddc4597f3c05a72017d3b1a1bf95c9f9e66ccfdc66dcd3bd328'
    'develop-a417664c.jar'              = 'f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1'
    'noob_3moves.epd'                   = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
}
foreach ($name in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath "$q\$name" -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($actual -ne $pinned[$name]) { Write-Host "REFUSED: $name has SHA-256 $actual"; exit 2 }
}
$run = @{
    New = "$q\continuation-history-741f1e60.jar"; Old = "$q\develop-a417664c.jar"; Tag = 'cont-hist-a417664c-gain'
    Elo0 = 0; Elo1 = 10; Alpha = 0.05; Beta = 0.05; MaxGames = 8000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 20261246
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
