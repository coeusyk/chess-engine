#Requires -Version 5.1
<#
.SYNOPSIS
    Self-play stability batch for the Vex chess engine.

.DESCRIPTION
    Runs the engine against itself for N games using cutechess-cli and checks for:
      - Crashes (engine process dying unexpectedly, a disconnect, or a stalled connection)
      - Time forfeits
      - Adjudicated illegal moves

    The run is a pass only if the match itself is valid. Cute Chess exits 0 after its engines are killed under
    -recover, and a run in which no game was played has no crash, forfeit or illegal move to count, so the three
    counts alone cannot show that the engine was exercised (#428). The script therefore fails when:
      - Cute Chess exits with a non-zero status, or
      - tools/match_validation.py (the same check tools/clop_tune.ps1 and tools/sprt.ps1 use) does not accept the
        log and PGN as a complete match of exactly -Games games (no game played, fewer or more games than requested,
        an abandoned or disconnected game, a missing closing line, or a Score line the games do not support).
    -Games must be even: with -repeat an odd count leaves an unpaired opening, which the validator reports as an
    incomplete match.

    Two-tier CCRL pre-submission stability gate:

    Tier 1 — crash/illegal-move gate (run first, ~30 min):
        .\tools\selfplay_batch.ps1 -Games 200 -TC "10+0.1" -Concurrency 2

    Tier 2 — CCRL TC time-forfeit check (run overnight, concurrency=1 matches CCRL hardware):
        .\tools\selfplay_batch.ps1 -Games 50 -TC "40/240" -Concurrency 1
        (CCRL tests at 40 moves / 4 minutes = 240 seconds in cutechess TC format)

    NOTE: TC values are passed directly to cutechess-cli and are in SECONDS.
          CCRL 40/4 (40 moves in 4 minutes) = -TC "40/240" here.
          Concurrency=1 is required for Tier 2 to match CCRL single-game-at-a-time conditions.

.PARAMETER Games
    Number of games to play (default: 200).

.PARAMETER TC
    Time control string passed to cutechess-cli in seconds (default: "10+0.1").
    CCRL 40/4 (4 minutes) = "40/240". Do NOT use "40/4" — that is 4 seconds.

.PARAMETER Concurrency
    Number of concurrent games (default: 1). Use 2 for Tier 1, 1 for Tier 2 (CCRL conditions).

.PARAMETER JarPath
    Explicit path to the engine-uci fat JAR. If omitted the script auto-detects the
    newest engine-uci-*.jar (excluding original-*) in engine-uci/target/.

.PARAMETER Openings
    Path to an EPD or PGN opening book file. When provided, games start from random
    positions drawn from this file (format=epd auto-detected for .epd files, otherwise pgn).
    Strongly recommended for corpus generation to ensure position diversity.
    Example: tools\quiet-labeled.epd

.PARAMETER OutputDir
    Directory for the PGN and the Cute Chess log of the run (default: tools\results next to this script). Both files
    are kept, because they are the evidence the validator decided on.
#>
param(
    [int]    $Games       = 200,
    [string] $TC          = "10+0.1",
    [int]    $Concurrency = 1,
    [string] $JarPath     = "",
    [string] $Openings    = "",
    [string] $OutputDir   = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$AnyFailed = $false

if ($Games -lt 2 -or $Games % 2 -ne 0) {
    Write-Error "-Games must be an even number of at least 2 (got $Games). With -repeat an odd count leaves an unpaired opening, which the match validation reports as an incomplete match."
    exit 1
}

function Pass { param([string]$Label)
    Write-Host "  [PASS] $Label" -ForegroundColor Green
}
function Fail {
    param([string]$Label, [string]$Detail = "")
    if ($Detail) {
        Write-Host "  [FAIL] $Label - $Detail" -ForegroundColor Red
    } else {
        Write-Host "  [FAIL] $Label" -ForegroundColor Red
    }
    $Script:AnyFailed = $true
}

# ---------------------------------------------------------------------------
# Resolve cutechess-cli
# ---------------------------------------------------------------------------
$Cutechess = $env:CUTECHESS
if (-not $Cutechess) {
    $cc = Get-Command 'cutechess-cli' -ErrorAction SilentlyContinue
    if ($cc) { $Cutechess = $cc.Source }
}
if (-not $Cutechess -or -not (Test-Path $Cutechess)) {
    Write-Error 'cutechess-cli not found. Set $env:CUTECHESS or add cutechess-cli.exe to PATH.'
    exit 1
}

# Resolve java: check JAVA_HOME exists, then JAVA env, then PATH
$Java = $null
if ($env:JAVA_HOME) {
    $candidate = Join-Path (Join-Path $env:JAVA_HOME 'bin') 'java.exe'
    if (Test-Path $candidate) { $Java = $candidate }
}
if (-not $Java -and $env:JAVA) { $Java = $env:JAVA }
if (-not $Java) {
    $javaCmd = Get-Command 'java' -ErrorAction SilentlyContinue
    if ($javaCmd) { $Java = $javaCmd.Source }
}
if (-not $Java) { $Java = 'java' }

# ---------------------------------------------------------------------------
# Resolve JAR
# ---------------------------------------------------------------------------
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $JarPath) {
    $targetDir  = Join-Path (Join-Path $repoRoot "engine-uci") "target"
    $candidates = @(Get-ChildItem -Path $targetDir -Filter "engine-uci-*.jar" -ErrorAction SilentlyContinue |
                  Where-Object { $_.Name -notlike "original-*" } |
                  Sort-Object LastWriteTime -Descending)
    if ($candidates.Count -gt 0) { $JarPath = $candidates[0].FullName }
}
if (-not $JarPath -or -not (Test-Path $JarPath)) {
    Write-Error "engine-uci fat JAR not found. Run: mvn package -pl engine-uci -am"
    exit 1
}

$JarName = Split-Path -Leaf $JarPath

# ---------------------------------------------------------------------------
# Resolve the match validator. Fail now, not after the games, when python or the validator is missing
# (same check as tools/clop_tune.ps1 and tools/sprt.ps1).
# ---------------------------------------------------------------------------
$validator = Join-Path $PSScriptRoot 'match_validation.py'
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command python3 -ErrorAction SilentlyContinue }
if (-not (Test-Path -LiteralPath $validator -PathType Leaf)) { Write-Error "Cannot validate the match: $validator is missing."; exit 1 }
if (-not $python) { Write-Error "Cannot validate the match: python was not found."; exit 1 }
# A Windows Store alias stub is found by Get-Command and fails when run, so probe the interpreter once now.
& $python.Source -c pass *> $null
if ($LASTEXITCODE -ne 0) { Write-Error "Cannot validate the match: '$($python.Source)' does not run (exit $LASTEXITCODE)."; exit 1 }

# ---------------------------------------------------------------------------
# Setup PGN and log output paths. Cute Chess appends to -pgnout, so the file name carries the start time.
# ---------------------------------------------------------------------------
$ResultsDir = if ($OutputDir) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir) } else { Join-Path $PSScriptRoot "results" }
if (-not (Test-Path $ResultsDir)) { New-Item -ItemType Directory -Path $ResultsDir | Out-Null }
$TS     = Get-Date -Format "yyyyMMdd_HHmmss"
$PgnOut = Join-Path $ResultsDir "selfplay_$TS.pgn"
$LogOut = Join-Path $ResultsDir "selfplay_$TS.txt"

Write-Host ""
Write-Host "Vex - Self-Play Stability Batch" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host "JAR         : $JarName"
Write-Host "Games       : $Games"
Write-Host "TC          : $TC"
Write-Host "Concurrency : $Concurrency"
Write-Host "Openings    : $(if ($Openings) { $Openings } else { 'startpos (no book)' })"
Write-Host "PGN output  : $PgnOut"
Write-Host "Cute Chess log: $LogOut"
Write-Host ""

# ---------------------------------------------------------------------------
# Run cutechess-cli
# ---------------------------------------------------------------------------
$openingsArgs = @()
if ($Openings) {
    if (-not (Test-Path $Openings)) { Write-Error "Openings file not found: $Openings"; exit 1 }
    $openFmt = if ($Openings -match '\.epd$') { 'epd' } else { 'pgn' }
    $openingsArgs = @("-openings", "file=$(Resolve-Path $Openings)", "format=$openFmt", "order=random")
}

$ccArgs = @(
    "-engine", "name=Vex-A", "cmd=$Java", "arg=-jar", "arg=$JarPath", "proto=uci",
    "-engine", "name=Vex-B", "cmd=$Java", "arg=-jar", "arg=$JarPath", "proto=uci",
    "-each", "tc=$TC"
) + $openingsArgs + @(
    "-games", "$Games",
    "-repeat",
    "-recover",
    "-resign",   "movecount=5",  "score=900",
    "-draw",     "movenumber=40", "movecount=8", "score=10",
    "-pgnout",   $PgnOut,
    "-concurrency", "$Concurrency"
)

Write-Host "Launching cutechess-cli...`n"
# The log is written as UTF-8 without a BOM for the validator (the tee cmdlet writes UTF-16 in Windows PowerShell 5.1)
# and echoed to the console as it arrives. It is kept next to the PGN.
$ccExit  = $null
$oldEAP  = $ErrorActionPreference
$ErrorActionPreference = "Continue"   # a stderr line from the child must not become a terminating error
$logWriter = New-Object System.IO.StreamWriter($LogOut, $false, (New-Object System.Text.UTF8Encoding($false)))
try {
    & $Cutechess @ccArgs 2>&1 | ForEach-Object { $text = [string]$_; $logWriter.WriteLine($text); Write-Host $text }
    $ccExit = $LASTEXITCODE
} finally {
    $logWriter.Close()
    $ErrorActionPreference = $oldEAP
}
$ccOutput = @(Get-Content -LiteralPath $LogOut -Encoding UTF8)

# ---------------------------------------------------------------------------
# Validate the match. Cute Chess exits 0 after its engines are killed under -recover, and with no game played the
# three counts below are all zero, so neither the exit status alone nor the counts show that the engine was exercised.
# tools/match_validation.py decides from the log and PGN that exactly $Games games finished normally, with no
# disconnect or stall, and its SCORE line carries the validated counts (wins, losses, draws).
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "Validating the match..." -ForegroundColor Cyan
$oldEAP = $ErrorActionPreference
$ErrorActionPreference = "Continue"   # keep the captured output, decide on the exit code
try {
    $verdictText = (& $python.Source $validator --log $LogOut --pgn $PgnOut --expected-games $Games --print-score 2>&1 | Out-String)
    $validatorExit = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $oldEAP
}
$validatedScore = @(($verdictText -split "`r?`n") | Where-Object { $_ -match '^SCORE \S+ \d+ \d+ \d+$' }) | Select-Object -Last 1
$matchValid  = ($validatorExit -eq 0) -and $validatedScore
$gamesPlayed = 0
if ($matchValid) {
    $f = $validatedScore -split ' '
    $gamesPlayed = [int]$f[2] + [int]$f[3] + [int]$f[4]
}

# ---------------------------------------------------------------------------
# Parse results
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "Analysing results..." -ForegroundColor Cyan

# "connection stalls" is the wording for a stalled connection, which match_validation.py counts as an abandoned game.
$crashes      = @($ccOutput | Select-String -Pattern "disconnects|loses on time by disconnecting|forfeits|connection stalls").Count
$timeForfeits = @($ccOutput | Select-String -Pattern "loses on time|time forfeit").Count
$illegalMoves = @($ccOutput | Select-String -Pattern "illegal move|Illegal move").Count

Write-Host ""
Write-Host "Results:" -ForegroundColor Cyan
Write-Host "  Games played  : $gamesPlayed (of $Games requested)"
Write-Host "  Cute Chess exit status : $ccExit"
Write-Host "  Crashes       : $crashes"
Write-Host "  Time forfeits : $timeForfeits"
Write-Host "  Illegal moves : $illegalMoves"
Write-Host ""

if ($ccExit -eq 0) { Pass "Cute Chess exit status 0" } else { Fail "Cute Chess exit status 0" "exit=$ccExit" }
if ($matchValid) {
    Pass "Valid match of exactly $Games games"
} else {
    Fail "Valid match of exactly $Games games" "match_validation.py exit=$validatorExit, evidence kept at $LogOut and $PgnOut"
    Write-Host $verdictText
}
if ($crashes -eq 0)      { Pass "Zero crashes" }       else { Fail "Zero crashes"       "count=$crashes" }
if ($timeForfeits -eq 0) { Pass "Zero time forfeits" } else { Fail "Zero time forfeits" "count=$timeForfeits" }
if ($illegalMoves -eq 0) { Pass "Zero illegal moves" } else { Fail "Zero illegal moves" "count=$illegalMoves" }

Write-Host ""
if ($AnyFailed) {
    Write-Host "RESULT: FAIL - stability issues detected" -ForegroundColor Red
    exit 1
} else {
    Write-Host "RESULT: PASS - $gamesPlayed games, 0 crashes, 0 time forfeits, 0 illegal moves" -ForegroundColor Green
    exit 0
}
