# Bounds from the mate distance (NEW, #612) against the integrated develop da1ae749 (OLD): gain test with Empyrean I, bounds [0, 10].
# Registration: docs/engineering/investigations/2026-12-28-mate-distance-bounds.md, "Registration of the two matches". The owner
# approved the two matches on 2026-12-29 under the exception to the criterion on longer mates, which stays recorded as failed.
# VEX_MATCH_DIR, JAVA and CUTECHESS must be set. Run from the repo folder beside the jars.
#   launch.ps1 -Prepare   writes arguments.json and plays nothing
#   launch.ps1            plays the match, and refuses when the arguments differ from arguments.json
param([switch]$Prepare)
$q = $env:VEX_MATCH_DIR
$net = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
$pinned = @{
    "$q\mate-distance.jar" = 'd5fe59623873139c053d4516735db497afe1626e1ee7a507e01f05e6cf4f802d'
    "$q\develop.jar"       = 'd53b03359bdeb89c2b17da3cdc72bfa190f88b99236a798ef477a65473b350d0'
    "$q\empyrean-1.nnue"   = $net
    "$q\noob_3moves.epd"   = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
    $env:CUTECHESS         = '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e'
}
foreach ($file in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($actual -ne $pinned[$file]) { Write-Host "REFUSED: $(Split-Path $file -Leaf) has SHA-256 $actual"; exit 2 }
}
$run = @{
    New = "$q\mate-distance.jar"; Old = "$q\develop.jar"; Tag = 'mate-distance-da1ae749-gain'
    Elo0 = 0; Elo1 = 10; Alpha = 0.05; Beta = 0.05; MaxGames = 8000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 20261252
    NewEngineDir = $q; OldEngineDir = $q
    NewOptions = @('Hash=16', 'EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue")
    OldOptions = @('Hash=16', 'EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue")
    NewNnueUuid = 'vex-own-1'; NewNnueSha256 = $net; OldNnueUuid = 'vex-own-1'; OldNnueSha256 = $net
    LogPath = "$q\gain\match.log"; PgnPath = "$q\gain\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$q\gain\arguments.json" }
else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$q\gain\arguments.json" }
exit $LASTEXITCODE
