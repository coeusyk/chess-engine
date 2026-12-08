# Per-position search signature or one JFR attribution run of a jar in this folder.
#   flux.ps1 -Mode signature -Name v070     (writes sig-v070.tsv, without the elapsed time column)
#   flux.ps1 -Mode jfr -Name v070           (writes v070.jfr and v070-jfr-bench.txt)
param(
    [Parameter(Mandatory = $true)][ValidateSet('signature', 'jfr')][string]$Mode,
    [Parameter(Mandatory = $true)][string]$Name
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$jar = "vex-$Name.jar"
if (-not (Test-Path $jar)) { throw "Missing $jar" }
$ErrorActionPreference = 'Continue'
if ($Mode -eq 'signature') {
    $out = & java --add-modules jdk.incubator.vector -cp $jar ReleaseComparisonHarness.java corpus.txt 13 16 2>$null
    if ($LASTEXITCODE -ne 0) { throw "Harness exited $LASTEXITCODE" }
    $rows = $out | ForEach-Object { $c = $_ -split "`t"; ($c[0..6] + $c[8]) -join "`t" }
    Set-Content "sig-$Name.tsv" $rows
    "rows=$($rows.Count - 1) sha256=$((Get-FileHash "sig-$Name.tsv").Hash.ToLower())"
} else {
    # DebugNonSafepoints: without it JIT-compiled samples are charged to the nearest safepoint's method.
    $out = & java --add-modules jdk.incubator.vector -XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints "-XX:StartFlightRecording=filename=$Name.jfr,settings=profile,jdk.ExecutionSample#period=2ms" -jar $jar --bench-raw 13 --bench-timing 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Bench exited $LASTEXITCODE" }
    Set-Content "$Name-jfr-bench.txt" $out
    $out | Select-Object -Last 4
}
