<#
.SYNOPSIS
    Deprecated PowerShell compatibility shim for issue #181. Delegates to tools/sprt_pgn_pipeline.py.
#>
param(
    [Parameter(Mandatory)][ValidateSet('QuietCorpus', 'BlunderCorpus', 'OpeningStats', 'All')][string]$Mode,
    [string]$PgnDir = "",
    [string]$StockfishPath = "",
    [string]$EngineJar = "",
    [string]$OutDir = "",
    [int]$SfDepth = 16,
    [int]$BlunderThresholdCp = 150,
    [int]$MinQuietPlies = 4,
    [int]$MaxAbsEvalCp = 500,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Write-Warning "tools/sprt_pgn_pipeline.ps1 is deprecated (#181); delegating to cross-platform tools/sprt_pgn_pipeline.py."

$modeMap = @{
    'QuietCorpus'   = 'quiet-corpus'
    'BlunderCorpus' = 'blunder-corpus'
    'OpeningStats'  = 'stats'
    'All'           = 'all'
}

$pyArgs = @(
    (Join-Path $PSScriptRoot 'sprt_pgn_pipeline.py'),
    '--mode', $modeMap[$Mode],
    '--sf-depth', "$SfDepth",
    '--blunder-threshold-cp', "$BlunderThresholdCp",
    '--min-quiet-plies', "$MinQuietPlies",
    '--max-abs-eval-cp', "$MaxAbsEvalCp"
)
if ($PgnDir -ne "") { $pyArgs += @('--pgn-dir', $PgnDir) }
if ($StockfishPath -ne "") { $pyArgs += @('--stockfish', $StockfishPath) }
if ($EngineJar -ne "") { $pyArgs += @('--engine-jar', $EngineJar) }
if ($OutDir -ne "") { $pyArgs += @('--out-dir', $OutDir) }
if ($DryRun) { $pyArgs += '--dry-run' }

if ($Mode -eq 'QuietCorpus') {
    $pyArgs += @('--sampling-mode', 'draw-only')
}

$python = if (Get-Command python3 -ErrorAction SilentlyContinue) { 'python3' } else { 'python' }
& $python @pyArgs
exit $LASTEXITCODE
