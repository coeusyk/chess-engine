# Bounds from the mate distance (NEW, #612) against the integrated develop da1ae749 (OLD): non-regression test with Classical, bounds [-10, 0].
# It is played only after the gain test beside it has accepted H1 as a valid run. Registration: docs/engineering/investigations/
# 2026-12-28-mate-distance-bounds.md, "Registration of the two matches". The owner approved the two matches on 2026-12-29.
# VEX_MATCH_DIR, JAVA and CUTECHESS must be set. Run from the repo folder beside the jars.
#   launch.ps1 -Prepare   writes arguments.json and plays nothing
#   launch.ps1            plays the match, and refuses when the arguments differ from arguments.json
param([switch]$Prepare)
$q = $env:VEX_MATCH_DIR
$pinned = @{
    "$q\mate-distance.jar" = 'd5fe59623873139c053d4516735db497afe1626e1ee7a507e01f05e6cf4f802d'
    "$q\develop.jar"       = 'd53b03359bdeb89c2b17da3cdc72bfa190f88b99236a798ef477a65473b350d0'
    "$q\noob_3moves.epd"   = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
    $env:CUTECHESS         = '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e'
}
foreach ($file in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($actual -ne $pinned[$file]) { Write-Host "REFUSED: $(Split-Path $file -Leaf) has SHA-256 $actual"; exit 2 }
}
$run = @{
    New = "$q\mate-distance.jar"; Old = "$q\develop.jar"; Tag = 'mate-distance-da1ae749-classical'
    Elo0 = -10; Elo1 = 0; Alpha = 0.05; Beta = 0.05; MaxGames = 8000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 20261253
    NewEngineDir = $q; OldEngineDir = $q
    NewOptions = @('Hash=16', 'EvalType=Classical')
    OldOptions = @('Hash=16', 'EvalType=Classical')
    LogPath = "$q\classical\match.log"; PgnPath = "$q\classical\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$q\classical\arguments.json" }
elseif (-not (Select-String -LiteralPath "$q\gain-ops\verdict.txt" -Pattern '^verdict ACCEPTED' -Quiet -ErrorAction SilentlyContinue)) {
    Write-Host 'REFUSED: the gain test has not accepted H1 in a valid run'; exit 5
}
else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$q\classical\arguments.json" }
exit $LASTEXITCODE
