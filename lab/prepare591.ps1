# Runs the registered commands of the record as they are written there, with two substitutions: the path separator after
# $Q (the runner is Linux) and the book hash (the book is not in the repository, a one line stand-in is used). Cute Chess
# is a stub: preparing starts no game. The verdict lines of the second block run on synthetic match files.
$ErrorActionPreference = 'Stop'
$doc = Get-Content docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md -Raw
$blocks = @([regex]::Matches($doc, '(?s)```powershell\r?\n(.*?)```') | ForEach-Object { $_.Groups[1].Value })
$Q = "$PWD/lab-out/q"
New-Item -ItemType Directory $Q | Out-Null
Copy-Item lab-jars/cand.jar "$Q/fail-high.jar"
Copy-Item lab-jars/base.jar "$Q/develop-22735a51.jar"
Copy-Item networks/empyrean-1/empyrean-1.nnue $Q
$book = 'tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd'
New-Item -ItemType Directory (Split-Path $book) -Force | Out-Null
Set-Content $book 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -'
Set-Content lab-out/cutechess-stub "#!/bin/sh`necho cutechess-cli stub"
chmod +x lab-out/cutechess-stub
$env:CUTECHESS = "$PWD/lab-out/cutechess-stub"

'--- first block, as registered'
$first = $blocks[-2].Replace('$Q\', '$Q/').Replace('2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347', (Get-FileHash $book).Hash)
Invoke-Expression $first
"jar hashes in prepared.json: NEW $($p.engines.new.sha256) OLD $($p.engines.old.sha256)"
$p.nnue_preflight | ConvertTo-Json -Depth 5

'--- the python line of the second block, preparing only, against the prepared record'
$second = $blocks[-1].Replace('$Q\', '$Q/')
$line = @($second -split "`n" | Where-Object { $_ -match '^python tools/fixed_count_match.py' })[0].Trim()
Invoke-Expression "$line --prepare-only --argument-manifest-path `"$Q/arguments2.json`""
if ($LASTEXITCODE) { throw 'the second command was refused' }

'--- the first command without the four pin flags'
$unpinned = @()
for ($i = 0; $i -lt $common.Count; $i++) { if ($common[$i] -like '--*-nnue-*') { $i++ } else { $unpinned += $common[$i] } }
python tools/fixed_count_match.py @unpinned --prepare-only --argument-manifest-path "$Q/arguments3.json" --provenance-path "$Q/prepared3.json" 2>&1
if (-not $LASTEXITCODE) { throw 'the command without pins was accepted' }
"refused with exit $LASTEXITCODE"

'--- verdict lines of the second block on synthetic matches'
$lines = $second -split "`n"
$start = @(0..($lines.Count - 1) | Where-Object { $lines[$_] -match '^\$lossNew' })[0]
$judge = $lines[$start..($lines.Count - 1)] -join "`n"
function game($i, $white, $result) {
    $black = if ($white -eq 'NEW') { 'OLD' } else { 'NEW' }
    "[Event `"t`"]`n[White `"$white`"]`n[Black `"$black`"]`n[Result `"$result`"]`n[FEN `"$i`"]`n`n1. e4 $result`n"
}
$wrong = 0
# name, opening pairs that NEW loses of 100, time losses of NEW, expected outcome
foreach ($case in @(@('draws', 0, 0, 'PASS'), @('losses', 30, 0, 'FAIL'), @('five time losses', 0, 5, 'PASS'), @('six time losses', 0, 6, 'void'))) {
    $name, $lost, $late, $want = $case
    $pgn = foreach ($i in 0..99) {
        foreach ($w in 'NEW', 'OLD') {
            $r = if ($i -ge $lost) { '1/2-1/2' } elseif ($w -eq 'NEW') { '0-1' } else { '1-0' }
            game $i $w $r
        }
    }
    Set-Content "$Q/match.pgn" ($pgn -join "`n")
    Set-Content "$Q/match.log" (@('Finished game 2 (NEW vs OLD): 1/2-1/2 {Draw by adjudication}') + @('Finished game 1 (NEW vs OLD): 0-1 {White loses on time}') * $late)
    $verdict = $null
    try { Invoke-Expression $judge; $got = $verdict } catch { "threw: $($_.Exception.Message)"; $got = if ($_.Exception.Message -like 'void*') { 'void' } else { 'error' } }
    "case $name : $got, expected $want"
    if ($got -ne $want) { $wrong++ }
}
if ($wrong) { throw "$wrong cases wrong" }
'PREPARE PASS'
exit 0
