# The three matches that Empyrean I (NEW) still needs against Classical (OLD) as a default, on the released jar of v0.10.0. Rules: README.md in this folder.
#   sprt-plain    both engines start as plain `java -jar`, without the vector module. SPRT 0 against 10 Elo, 5+0.05, one thread, Hash 16, at most 4,000 games
#   sprt-module   the same with the vector module, at most 2,000 games
#   long          with the vector module, 100 games at 60+0.6, four threads, Hash 64, no adjudication
# "-2" behind a name is its one repetition after a void match, with the spare seed. run.sh starts this script from the repo folder.
#   VEX_RUN_DIR, VEX_MATCH_NAME, JAVA and CUTECHESS set. -Prepare writes arguments.json and plays nothing. Without it the match is refused when the arguments differ.
param([switch]$Prepare)
$ErrorActionPreference = 'Stop'
$q = $env:VEX_RUN_DIR; $name = $env:VEX_MATCH_NAME; $m = "$q\$name"; $kind = $name -replace '-2$', ''
$seed = @{ 'sprt-plain' = 2027010111; 'sprt-plain-2' = 2027010121; 'sprt-module' = 2027010112; 'sprt-module-2' = 2027010122; 'long' = 2027010113; 'long-2' = 2027010123 }[$name]
if (-not $seed) { Write-Host "REFUSED: $name is not a registered match"; exit 2 }
$network = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
$pinned = @{
    "$q\new.jar"         = 'c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c'
    "$q\empyrean-1.nnue" = $network
    "$q\noob_3moves.epd" = '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347'
    $env:CUTECHESS       = '8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e'
}
foreach ($file in $pinned.Keys) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    if ($actual -ne $pinned[$file]) { Write-Host "REFUSED: $(Split-Path $file -Leaf) has SHA-256 $actual"; exit 2 }
}
foreach ($v in 'JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS') { if ([Environment]::GetEnvironmentVariable($v)) { Write-Host "REFUSED: $v is set"; exit 2 } }
if (-not $Prepare -and (Get-Process cutechess* -ErrorAction SilentlyContinue)) { Write-Host 'REFUSED: Cute Chess is running'; exit 4 }
$nnue = @('EvalType=NNUE', 'StrictNnue=true', "EvalFile=$q\empyrean-1.nnue")

if ($kind -ne 'long') {
    $common = @('Hash=16', 'PawnHashSize=1', 'OwnBook=false', 'SyzygyOnline=false')
    $run = @{
        New = "$q\new.jar"; Old = "$q\new.jar"; Tag = $name; NoVectorModule = ($kind -eq 'sprt-plain')
        Elo0 = 0; Elo1 = 10; Alpha = 0.05; Beta = 0.05; BonferroniM = 1; MaxGames = @{ 'sprt-plain' = 4000; 'sprt-module' = 2000 }[$kind]
        TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
        StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = $seed
        NewEngineDir = $q; OldEngineDir = $q; NewOptions = $common + $nnue; OldOptions = $common + @('EvalType=Classical')
        NewNnueUuid = 'vex-own-1'; NewNnueSha256 = $network
        LogPath = "$m\match.log"; PgnPath = "$m\match.pgn"
    }
    if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$m\arguments.json" } else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$m\arguments.json" }
    exit $LASTEXITCODE
}

# The long match has no SPRT and no adjudication, and sprt.ps1 always adds both. A search with four threads does not repeat its scores, so evaluator_check.py cannot show
# who played. Cute Chess therefore prints what the engines say (-debug all: version 1.5.1 refuses the option without a value), and the lines that name the network go to engines.log.
$side = { param($label, $options) @('-engine', "name=$label", "cmd=$(Join-Path $env:JAVA 'bin\java.exe')", 'arg=--add-modules', 'arg=jdk.incubator.vector', 'arg=-jar', "arg=$q\new.jar",
        "dir=$q", 'proto=uci', 'option.Threads=4', 'option.Hash=64', 'option.OwnBook=false', 'option.SyzygyOnline=false') + @($options | ForEach-Object { "option.$_" }) }
$arguments = (& $side 'NEW' $nnue) + (& $side 'OLD' @('EvalType=Classical')) + @('-each', 'tc=60+0.6', '-games', '100', '-repeat', '-recover', '-concurrency', '2', '-ratinginterval', '10',
    '-pgnout', "$m\match.pgn", '-openings', "file=$q\noob_3moves.epd", 'format=epd', 'order=random', 'plies=4', '-srand', "$seed", '-debug', 'all')
$manifest = [ordered]@{ Executable = [IO.Path]::GetFullPath($env:CUTECHESS); Arguments = $arguments } | ConvertTo-Json -Depth 5
if ($Prepare) { $manifest | Set-Content -LiteralPath "$m\arguments.json" -Encoding UTF8; exit 0 }
if (((Get-Content -LiteralPath "$m\arguments.json" -Raw) -replace '\s') -cne ($manifest -replace '\s')) { Write-Host 'REFUSED: the arguments differ from the prepared ones'; exit 2 }
$log = [IO.StreamWriter]::new("$m\match.log", $false); $log.AutoFlush = $true
$engines = [IO.StreamWriter]::new("$m\engines.log", $false); $engines.AutoFlush = $true
$ErrorActionPreference = 'Continue'  # what Java writes to its error stream is no error of this script, as in sprt.ps1
try {
    & $env:CUTECHESS @arguments 2>&1 | ForEach-Object {
        if ("$_" -match '^\d+ [<>]') { if ("$_" -match 'info string|setoption name (EvalType|EvalFile|StrictNnue|Threads) ') { $engines.WriteLine("$_") } }
        else { Write-Host "$_"; $log.WriteLine("$_") }
    }
    $code = $LASTEXITCODE
} finally { $log.Close(); $engines.Close() }
exit $code
