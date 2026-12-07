# Test double for cutechess-cli, used by tools/tests/test_clop_tune_ingestion.py. It ignores the engines and every match
# setting. It prints the log file named by CLOP_STUB_LOG, copies the PGN file named by CLOP_STUB_PGN to the -pgnout path
# it was given, and exits with CLOP_STUB_EXIT (default 0).
Set-StrictMode -Off
$pgnOut = $null
for ($i = 0; $i -lt $args.Count; $i++) {
    if ($args[$i] -eq '-pgnout') { $pgnOut = $args[$i + 1] }
}
if ($env:CLOP_STUB_PGN -and $pgnOut) { Copy-Item -LiteralPath $env:CLOP_STUB_PGN -Destination $pgnOut -Force }
Get-Content -LiteralPath $env:CLOP_STUB_LOG
$code = 0
if ($env:CLOP_STUB_EXIT) { $code = [int]$env:CLOP_STUB_EXIT }
exit $code
