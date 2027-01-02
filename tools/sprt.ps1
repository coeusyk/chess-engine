<#
.SYNOPSIS
    Run a SPRT test between two engine JARs using cutechess-cli.

.DESCRIPTION
    Runs a Sequential Probability Ratio Test between a new and old engine JAR.
    Supports Bonferroni correction for multiple comparisons.
    Results and PGN are written to tools/results/.

    Run from the chess-engine/ directory:
        .\tools\sprt.ps1 -New <newJar> -Old <oldJar> -Tag <tag>

.PARAMETER New
    Path to the new (candidate) engine JAR.

.PARAMETER Old
    Path to the old (baseline) engine JAR.

.PARAMETER Tag
    Short name used in output file names (e.g., "phase13-b1-kingsafety").

.PARAMETER BonferroniM
    Number of simultaneous hypotheses (default 1 = no correction).
    Sets alpha = beta = 0.05 / BonferroniM.

.PARAMETER Elo0
    H0 Elo difference (default 0).

.PARAMETER Elo1
    H1 Elo difference (default 10).

.PARAMETER TC
    Time control string passed to cutechess-cli (default '60+0.6').

.PARAMETER Concurrency
    Number of games to run in parallel (default 2).

.PARAMETER EngineThreads
    Number of threads per engine instance (default 1).

.PARAMETER MinGames
    Legacy cap hint. With MaxGames omitted, can raise its default of 20,000. It never delays an SPRT stop.

.PARAMETER StrictInputs
    For registered matches. Require a usable opening book or explicit AllowStartpos, use MaxGames for the game cap, and
    require EvalType on both sides. The preflight then starts both engines and checks the evaluator that they use.

.PARAMETER AllowStartpos
    Deliberately start every game from the initial position. Cannot be combined with OpeningsFile.

.PARAMETER OpeningsFile
    Path to an EPD opening book. Auto-detected from tools/noob_3moves.epd if empty.

.PARAMETER OpeningOrder
    Cutechess opening order, 'random' (default, unchanged behavior) or 'sequential' (use the file top to bottom,
    so a frozen opening list is played in a fixed order).

.PARAMETER Seed
    Optional, opt-in (#319): a non-negative integer passed to Cute Chess as -srand so the opening order can be
    replayed. Default -1 means no seed: nothing is added to the argument array, so every existing invocation and
    every prepared manifest is unchanged. The seed used is printed and is part of the argument manifest.

.PARAMETER ResignTwoSided
    Optional, opt-in: append twosided=true to Cute Chess's -resign group so a game is resigned only when both
    engines agree on the winning/losing threshold. Default: off, and the argument array is unchanged.

.PARAMETER NewOptions
    Extra UCI options for the New engine only, as "Name=Value" strings. For NNUE,
    include EvalType=NNUE, an absolute EvalFile, and StrictNnue=true. Default: none.

.PARAMETER OldOptions
    Extra UCI options for the Old engine only, as "Name=Value" strings. Default: none.

.PARAMETER NewEngineDir
    Optional, opt-in: explicit working directory passed to Cute Chess as dir= for the New engine.
    Default: empty (nothing is added, so existing manifests are unchanged).

.PARAMETER OldEngineDir
    Optional, opt-in: explicit working directory passed to Cute Chess as dir= for the Old engine.
    Default: empty (nothing is added, so existing manifests are unchanged).

.PARAMETER NewJvmArgs
    Opt-in (#412): -Dname=value system properties for the New engine JVM only, for example -Dvex.off=lmr to switch one
    search feature off. They are placed between --add-modules and -jar. Default: none, and then the argument array is
    unchanged. OldJvmArgs applies to the Old engine.

.PARAMETER NoVectorModule
    Optional, opt-in: start both engines without --add-modules jdk.incubator.vector, as a plain java -jar does.
    Default: off, and the argument array is unchanged.

.PARAMETER NewNnueUuid
    Pinned network UUID when NewOptions selects NNUE. OldNnueUuid applies to OldOptions.

.PARAMETER NewNnueSha256
    Pinned network SHA-256 when NewOptions selects NNUE. OldNnueSha256 applies to OldOptions.

.PARAMETER LogPath
    Optional exact path for the authoritative log. Must be supplied together with PgnPath.
    When omitted, the existing timestamped tools/results path is used.

.PARAMETER PgnPath
    Optional exact path for the authoritative PGN. Must be supplied together with LogPath.
    When omitted, the existing timestamped tools/results path is used.

.PARAMETER PrepareOnly
    Resolve inputs and export arguments without launching Cute Chess. Requires ArgumentManifestPath.

.PARAMETER ArgumentManifestPath
    Optional JSON record of the exact executable and argument array, written before launch.

.PARAMETER ExpectedArgumentManifestPath
    Optional prepared JSON manifest. Refuse to launch if the executable or arguments differ.
#>
param(
    [Parameter(Mandatory)][string]$New,
    [Parameter(Mandatory)][string]$Old,
    [string]$Tag          = "sprt",
    [int]   $BonferroniM  = 1,
    [double]$Alpha        = 0.05,
    [double]$Beta         = 0.05,
    [double]$Elo0         = 0,
    [double]$Elo1         = 10,
    [string]$TC           = "60+0.6",
    [int]   $Concurrency  = 2,
    [int]   $EngineThreads = 1,
    [int]   $MinGames     = 0,
    [int]   $MaxGames     = 0,
    [string]$OpeningsFile = "",
    [switch]$StrictInputs,
    [switch]$AllowStartpos,
    [ValidateSet('random','sequential')][string]$OpeningOrder = 'random',
    [long]  $Seed = -1,
    [switch]$ResignTwoSided,
    [string[]]$NewOptions = @(),
    [string[]]$OldOptions = @(),
    [string]$NewEngineDir = "",
    [string]$OldEngineDir = "",
    [string[]]$NewJvmArgs = @(),
    [string[]]$OldJvmArgs = @(),
    [switch]$NoVectorModule,
    [string]$NewNnueUuid = "",
    [string]$NewNnueSha256 = "",
    [string]$OldNnueUuid = "",
    [string]$OldNnueSha256 = "",
    [string]$LogPath = "",
    [string]$PgnPath = "",
    [switch]$PrepareOnly,
    [string]$ArgumentManifestPath = "",
    [string]$ExpectedArgumentManifestPath = ""
)

# ─── Color-balance warning thresholds (issue #213) ───────────────────────────
# Informational only: reports the White/Black score split periodically so a
# persistent color asymmetry (as investigated in #213) is visible during a
# run instead of only in a post-hoc PGN audit. Never affects SPRT stopping.
$ColorCheckMinGames    = 400
$ColorCheckIntervalGames = 200

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ─── Locate cutechess-cli ────────────────────────────────────────────────────
$Cutechess = $env:CUTECHESS
if (-not $Cutechess) {
    $cmd = Get-Command 'cutechess-cli' -ErrorAction SilentlyContinue
    $Cutechess = if ($cmd) { $cmd.Source } else { $null }
}
if (-not $Cutechess -or -not (Test-Path $Cutechess)) {
    Write-Error "cutechess-cli not found. Set `$env:CUTECHESS or add cutechess-cli.exe to PATH."
    exit 1
}

# ─── Locate Java ────────────────────────────────────────────────────────────
$Java = if ($env:JAVA) {
    Join-Path $env:JAVA 'bin\java.exe'
} elseif ($env:JAVA_HOME) {
    Join-Path $env:JAVA_HOME 'bin\java.exe'
} else {
    'java'
}

# ─── Resolve JARs ────────────────────────────────────────────────────────────
$NewResolved = Resolve-Path $New -ErrorAction SilentlyContinue
if (-not $NewResolved) { Write-Error "New engine JAR not found: $New"; exit 1 }
$OldResolved = Resolve-Path $Old -ErrorAction SilentlyContinue
if (-not $OldResolved) { Write-Error "Old engine JAR not found: $Old"; exit 1 }

# ─── SPRT alpha / beta (Bonferroni correction) ───────────────────────────────
$alpha = $Alpha / $BonferroniM
$beta  = $Beta  / $BonferroniM

# ─── Opening book ────────────────────────────────────────────────────────────
foreach ($side in @(@('New', $NewOptions), @('Old', $OldOptions))) {
    if ($StrictInputs -and -not (@($side[1]) -match '^\s*EvalType\s*=')) {
        throw "The $($side[0]) side names no evaluator. StrictInputs needs EvalType=Classical or EvalType=NNUE on both sides."
    }
}
if ($StrictInputs -and $MinGames -ne 0) {
    throw 'MinGames does not impose a stop barrier. Use -MaxGames to set the cap.'
}
if ($AllowStartpos -and $PSBoundParameters.ContainsKey('OpeningsFile')) {
    throw 'AllowStartpos cannot be combined with OpeningsFile.'
}
if (-not $AllowStartpos -and $OpeningsFile -eq "") {
    $defaultBook = Join-Path $PSScriptRoot 'noob_3moves.epd'
    $hasDefaultBook = if ($StrictInputs) { Test-Path -LiteralPath $defaultBook -PathType Leaf } else { Test-Path $defaultBook }
    if ($hasDefaultBook) { $OpeningsFile = $defaultBook }
}
$openingsArgs = @()
# Fail closed: an explicitly requested book that is missing must not silently become startpos games.
if ($PSBoundParameters.ContainsKey('OpeningsFile') -and ($OpeningsFile -eq "" -or -not (Test-Path -LiteralPath $OpeningsFile -PathType Leaf))) {
    throw "Opening book not found: $OpeningsFile"
}
if ($StrictInputs -and -not $AllowStartpos) {
    if ($OpeningsFile -eq '' -or -not (Test-Path -LiteralPath $OpeningsFile -PathType Leaf)) {
        throw 'No opening book. Pass -OpeningsFile or explicitly opt in to -AllowStartpos.'
    }
    if ((Get-Item -LiteralPath $OpeningsFile).Length -eq 0) { throw "Opening book is empty: $OpeningsFile" }
}
if ($OpeningsFile -ne "" -and ($StrictInputs -or (Test-Path $OpeningsFile))) {
    $openingsArgs = @("-openings", "file=$OpeningsFile", "format=epd", "order=$OpeningOrder", "plies=4")
}

# ─── Output paths ────────────────────────────────────────────────────────────
$ResultsDir = Join-Path $PSScriptRoot 'results'
$hasLogPath = -not [string]::IsNullOrWhiteSpace($LogPath)
$hasPgnPath = -not [string]::IsNullOrWhiteSpace($PgnPath)
if ($hasLogPath -xor $hasPgnPath) {
    throw "-LogPath and -PgnPath must be supplied together."
}

if ($hasLogPath) {
    # Resolve against the PowerShell location, not the .NET process directory (which Set-Location does not change).
    $PgnOut = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PgnPath)
    $LogOut = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($LogPath)
    if ($PgnOut -eq $LogOut) { throw "-LogPath and -PgnPath must be different files." }
    foreach ($outputPath in @($PgnOut, $LogOut)) {
        $parent = Split-Path -Parent $outputPath
        if ($parent -and -not (Test-Path $parent)) {
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
        }
    }
} else {
    if (-not (Test-Path $ResultsDir)) { New-Item -ItemType Directory -Path $ResultsDir | Out-Null }
    $TS     = Get-Date -Format 'yyyyMMdd_HHmmss'
    $PgnOut = Join-Path $ResultsDir "sprt_${Tag}_${TS}.pgn"
    $LogOut = Join-Path $ResultsDir "sprt_${Tag}_${TS}.log"
}

# ─── Summary header ──────────────────────────────────────────────────────────
Write-Host "SPRT: new vs old  ELO0=$Elo0 ELO1=$Elo1 alpha=$alpha beta=$beta  TC=$TC  concurrency=$Concurrency  threads/engine=$EngineThreads$(if ($MaxGames -gt 0) { "  maxGames=$MaxGames" })"
Write-Host "NEW : $($NewResolved.Path)"
Write-Host "OLD : $($OldResolved.Path)"
Write-Host "PGN : $PgnOut"
Write-Host "LOG : $LogOut"
if ($openingsArgs.Count -gt 0) {
    Write-Host "Opening book: $OpeningsFile"
} else {
    Write-Host "Opening book: (none)"
}
if ($MinGames -gt 0) { Write-Host "Legacy cap hint (not a stop barrier): $MinGames" }
Write-Host ""

# ─── Build cutechess-cli arguments ───────────────────────────────────────────
$maxGames = if ($MaxGames -gt 0) { $MaxGames } elseif ($MinGames -gt 0) { [math]::Max($MinGames, 20000) } else { 20000 }

foreach ($jvmArg in @($NewJvmArgs) + @($OldJvmArgs)) {
    # Same rule as check_jvm_args in sprt_linux.py: non-empty name and value, no whitespace, case sensitive, whole string.
    if ($jvmArg -cnotmatch '^-D[^=\s]+=\S+\z') { throw "A JVM argument must be a -Dname=value system property with a non-empty name and value and no whitespace, got '$jvmArg'." }
}
$newOptionArgs = @($NewOptions | ForEach-Object { "option.$_" })
$oldOptionArgs = @($OldOptions | ForEach-Object { "option.$_" })

function Resolve-EngineDir([string]$Label, [string]$Dir, [bool]$WasBound) {
    if (-not $WasBound) { return "" }
    if ([string]::IsNullOrWhiteSpace($Dir)) { throw "$Label engine working directory cannot be empty." }
    # Resolve against the PowerShell location, not the .NET process directory (which Set-Location does not change).
    $resolved = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dir)
    if (-not (Test-Path -LiteralPath $resolved -PathType Container)) {
        throw "$Label engine working directory not found: $Dir"
    }
    $full = [IO.Path]::GetFullPath($resolved)
    $root = [IO.Path]::GetPathRoot($full)
    while ($full.Length -gt $root.Length -and ($full.EndsWith('\') -or $full.EndsWith('/'))) {
        $full = $full.Substring(0, $full.Length - 1)
    }
    return $full
}
$newEngineDirResolved = Resolve-EngineDir 'New' $NewEngineDir $PSBoundParameters.ContainsKey('NewEngineDir')
$oldEngineDirResolved = Resolve-EngineDir 'Old' $OldEngineDir $PSBoundParameters.ContainsKey('OldEngineDir')
$newEngineDirArgs = if ($newEngineDirResolved) { @("dir=$newEngineDirResolved") } else { @() }
$oldEngineDirArgs = if ($oldEngineDirResolved) { @("dir=$oldEngineDirResolved") } else { @() }

$newJvmArgTokens = @($NewJvmArgs | ForEach-Object { "arg=$_" })
$oldJvmArgTokens = @($OldJvmArgs | ForEach-Object { "arg=$_" })
$resignArgs = @("-resign", "movecount=5", "score=400")
if ($ResignTwoSided) { $resignArgs += "twosided=true" }

$ccArgs = @("-engine", "name=NEW", "cmd=$Java", "arg=--add-modules", "arg=jdk.incubator.vector")
$ccArgs += $newJvmArgTokens
$ccArgs += @("arg=-jar", "arg=$($NewResolved.Path)")
$ccArgs += $newEngineDirArgs
$ccArgs += @("proto=uci", "option.Threads=$EngineThreads")
$ccArgs += $newOptionArgs
$ccArgs += @("-engine", "name=OLD", "cmd=$Java", "arg=--add-modules", "arg=jdk.incubator.vector")
$ccArgs += $oldJvmArgTokens
$ccArgs += @("arg=-jar", "arg=$($OldResolved.Path)")
$ccArgs += $oldEngineDirArgs
$ccArgs += @("proto=uci", "option.Threads=$EngineThreads")
$ccArgs += $oldOptionArgs
$ccArgs += @(
    "-each", "tc=$TC",
    "-games", "$maxGames",
    "-repeat",
    "-recover"
)
$ccArgs += $resignArgs
$ccArgs += @(
    "-draw", "movenumber=40", "movecount=8", "score=10",
    "-sprt", "elo0=$Elo0", "elo1=$Elo1", "alpha=$alpha", "beta=$beta",
    "-concurrency", "$Concurrency",
    "-ratinginterval", "10",
    "-pgnout", $PgnOut
)

if ($openingsArgs.Count -gt 0) {
    $ccArgs += $openingsArgs
}
if ($Seed -ge 0) {
    $ccArgs += @("-srand", "$Seed")
    Write-Host "Opening seed: $Seed"
}
if ($NoVectorModule) {
    $ccArgs = @($ccArgs | Where-Object { $_ -cne 'arg=--add-modules' -and $_ -cne 'arg=jdk.incubator.vector' })
    Write-Host 'Vector module: off for both engines'
}

if ($PrepareOnly -and [string]::IsNullOrWhiteSpace($ArgumentManifestPath)) {
    throw 'PrepareOnly requires ArgumentManifestPath.'
}
$argumentManifest = [ordered]@{ Executable = [IO.Path]::GetFullPath($Cutechess); Arguments = @($ccArgs) }
if ($ExpectedArgumentManifestPath) {
    $expected = Get-Content -LiteralPath $ExpectedArgumentManifestPath -Raw | ConvertFrom-Json
    if ($expected.Executable -cne $argumentManifest.Executable -or
        (ConvertTo-Json -InputObject @($expected.Arguments) -Compress) -cne
        (ConvertTo-Json -InputObject @($ccArgs) -Compress)) {
        throw 'Actual Cute Chess arguments differ from the prepared manifest.'
    }
}
$verifyEvaluator = ($NewNnueUuid -or $NewNnueSha256 -or $OldNnueUuid -or $OldNnueSha256 -or
    (($NewOptions + $OldOptions) | Where-Object {
        $_ -match '^\s*(EvalType|EvalFile|StrictNnue)\s*(=|$)' -and $_ -ine 'EvalType=Classical'
    }))
# One side alone naming Classical is checked as well: the other jar may start with NNUE.
$newNamed = @($NewOptions | Where-Object { $_ -match '^\s*EvalType\s*=' }).Count -gt 0
$oldNamed = @($OldOptions | Where-Object { $_ -match '^\s*EvalType\s*=' }).Count -gt 0
# PrepareOnly leaves that to the launch, because release-strength-sprt.ps1 -ValidateOnly prepares with files that are no engines.
if ($StrictInputs -or ($newNamed -ne $oldNamed -and -not $PrepareOnly)) { $verifyEvaluator = $true }
if (-not $newNamed -and -not $oldNamed) {
    Write-Warning ('Neither side names EvalType, so each jar plays its own default: NNUE since 2027-01-02, Classical before. ' +
        'A change of Classical is not tested by jars that start with NNUE.')
}
if ($verifyEvaluator) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { $python = Get-Command python3 -ErrorAction SilentlyContinue }
    if (-not $python) { throw 'NNUE pre-flight requires Python. Not launching.' }
    $preflightPath = Join-Path $PSScriptRoot 'nnue_preflight.py'
    if (-not (Test-Path -LiteralPath $preflightPath -PathType Leaf)) {
        throw 'NNUE pre-flight script is missing. Not launching.'
    }

    # A UTF-8 request file preserves exact argument tokens, including spaces and Unicode in paths,
    # across Windows PowerShell 5.1 and pwsh. The bridge writes the provenance and rechecks the files.
    $request = @{
        manifest = $argumentManifest
        pins = @{ new = @($NewNnueUuid, $NewNnueSha256); old = @($OldNnueUuid, $OldNnueSha256) }
        inputs = @{ 'opening book' = $OpeningsFile; 'expected argument manifest' = $ExpectedArgumentManifestPath;
                    launcher = $PSCommandPath;
                    'completion validator' = (Join-Path $PSScriptRoot 'match_validation.py') }
        outputs = @{ log = $LogOut; PGN = $PgnOut; 'argument manifest' = $ArgumentManifestPath;
                     provenance = "$LogOut.provenance.json" }
    }
    $requestPath = [IO.Path]::GetTempFileName()
    try {
        $request | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $requestPath -Encoding UTF8
        & $python $preflightPath match $requestPath
        if ($LASTEXITCODE -ne 0) { throw "NNUE pre-flight failed (exit $LASTEXITCODE). Not launching." }
    } finally {
        Remove-Item -LiteralPath $requestPath -ErrorAction SilentlyContinue
    }
} elseif ($ArgumentManifestPath) {
    $argumentManifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $ArgumentManifestPath -Encoding UTF8
}
if ($PrepareOnly) { return }

# Completion is validated after the run (see the end of this script). Fail now, not after hours of play, when
# the validator or python is not available next to this script.
$validator = Join-Path $PSScriptRoot 'match_validation.py'
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command python3 -ErrorAction SilentlyContinue }
if (-not (Test-Path -LiteralPath $validator -PathType Leaf)) { throw "Cannot validate completion: $validator is missing. Not launching." }
if (-not $python) { throw "Cannot validate completion: python was not found. Not launching." }

# ─── Run cutechess-cli ───────────────────────────────────────────────────────
# Parses cutechess-cli's own "Finished game N (White vs Black): result" lines as they
# stream by (format confirmed against real SPRT logs in tools/results/*.log) to tally a
# running White/Black score split. This mirrors -- and never touches -- the existing
# -sprt stopping logic: it only ever prints an extra informational line.
$whiteWins = 0
$whiteLosses = 0
$draws = 0
$nextColorCheckpoint = $ColorCheckMinGames

$logWriter = New-Object System.IO.StreamWriter($LogOut, $false)
$logWriter.AutoFlush = $true
$nativeExitCode = $null
$previousErrorPreference = $ErrorActionPreference
# Windows PowerShell 5.1 turns redirected native stderr into ErrorRecords.
$ErrorActionPreference = 'Continue'
try {
    & $Cutechess @ccArgs 2>&1 | ForEach-Object -ErrorAction Stop {
        $line = $_
        Write-Host $line
        $logWriter.WriteLine($line)

        if ($line -match '^Finished game \d+ \(\S+ vs \S+\): (\S+)') {
            $result = $Matches[1]
            # Tally only recognised result strings, and derive the game count from the
            # tallies themselves (rather than an independent counter) so an unexpected
            # cutechess-cli result string can never silently desync numerator/denominator.
            switch ($result) {
                '1-0'     { $whiteWins++ }
                '0-1'     { $whiteLosses++ }
                '1/2-1/2' { $draws++ }
            }
            $completedGames = $whiteWins + $whiteLosses + $draws

            if ($completedGames -ge $nextColorCheckpoint) {
                $n = $completedGames
                $whiteScore = ($whiteWins + 0.5 * $draws) / $n
                $blackScore = 1 - $whiteScore

                # Empirical (not assumed-binomial) per-game variance from the actual W/L/D
                # counts -- same methodology as the #213 investigation doc.
                $varWin  = $whiteWins   * [Math]::Pow((1   - $whiteScore), 2)
                $varDraw = $draws       * [Math]::Pow((0.5 - $whiteScore), 2)
                $varLoss = $whiteLosses * [Math]::Pow((0   - $whiteScore), 2)
                $variance = ($varWin + $varDraw + $varLoss) / ($n - 1)
                $se = [Math]::Sqrt($variance / $n)

                $z = 0
                if ($se -gt 0) { $z = ($whiteScore - 0.5) / $se }
                $ciLow  = $whiteScore - 1.96 * $se
                $ciHigh = $whiteScore + 1.96 * $se

                $msg = "[color-balance check @ $n games] White={0:P1}  Black={1:P1}  95% CI=[{2:P1}, {3:P1}]  z={4:F3}  (informational only -- issue #213, does not affect SPRT stopping)" -f $whiteScore, $blackScore, $ciLow, $ciHigh, $z
                Write-Host ""
                Write-Host $msg
                Write-Host ""

                $nextColorCheckpoint += $ColorCheckIntervalGames
            }
        }
    }
    $nativeExitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $previousErrorPreference
    $logWriter.Flush()
    $logWriter.Close()
}
if ($verifyEvaluator) {
    $postManifestPath = $ArgumentManifestPath
    $tempPostManifest = $null
    if (-not $postManifestPath) {
        $tempPostManifest = [IO.Path]::GetTempFileName()
        $argumentManifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $tempPostManifest -Encoding UTF8
        $postManifestPath = $tempPostManifest
    }
    try {
        & $python.Source $preflightPath recheck "$LogOut.provenance.json" $postManifestPath
        if ($LASTEXITCODE -ne 0) { throw "NNUE identity changed during the run. Evidence retained at $LogOut" }
    } finally {
        if ($tempPostManifest) { Remove-Item -LiteralPath $tempPostManifest -ErrorAction SilentlyContinue }
    }
}
if ($nativeExitCode -ne 0) { throw "Cute Chess exited with code $nativeExitCode. Evidence retained at $LogOut" }

# Exit code 0 does not mean the SPRT finished: with -recover Cute Chess ends the match after its engines are
# killed and still exits 0 (#296). Completion is decided from the log and PGN by tools/match_validation.py.
& $python.Source $validator --log $LogOut --pgn $PgnOut --expected-games $maxGames --sprt --max-unterminated $Concurrency
if ($LASTEXITCODE -ne 0) { throw "The run did not complete (see the classification above). Evidence retained at $LogOut" }

# Lightweight PGN pass for a run that is already valid. It is separate from the verdict above: it writes
# <pgn stem>.postprocess/postprocess_status.json and can fail without touching the result (no Stockfish, no corpus).
try {
    & $python.Source (Join-Path $PSScriptRoot 'sprt_pgn_pipeline.py') --post-run $PgnOut --engine-jar $NewResolved.Path
    if ($LASTEXITCODE -ne 0) { Write-Warning "Post-processing exited with code $LASTEXITCODE; the SPRT verdict is unaffected." }
} catch {
    Write-Warning "Post-processing failed; the SPRT verdict is unaffected: $_"
}
$global:LASTEXITCODE = 0  # the child's exit code is not this script's result

Write-Host ""
Write-Host "SPRT complete. Log: $LogOut"
