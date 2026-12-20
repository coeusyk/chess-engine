$ErrorActionPreference = 'Stop'
Set-Location 'C:\tmp\vex-flux2-545'
$jar = 'C:\tmp\vex-flux2-545\assets\ref-af6c507f-bundled.jar'
$outDir = 'C:\tmp\vex-flux2-545\slice1-jfr'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

# Preflight: CPU <= 15% over 6 x 5s samples, free memory >= 4096 MiB (same floor as native-bench-pairs.ps1)
$samples = @()
for ($i = 0; $i -lt 6; $i++) {
    $cpu = (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples[0].CookedValue
    $samples += [double]$cpu
    Start-Sleep -Seconds 5
}
$cpuMean = ($samples | Measure-Object -Average).Average
$os = Get-CimInstance Win32_OperatingSystem
$freeMiB = [math]::Round($os.FreePhysicalMemory / 1024, 1)
$preflight = [ordered]@{
    timestamp_utc = (Get-Date).ToUniversalTime().ToString('o')
    cpu_samples = $samples
    cpu_mean = [math]::Round($cpuMean, 2)
    free_mib = $freeMiB
    java_version = ((& java -version 2>&1) -join ' ')
    jar_sha256 = (Get-FileHash $jar -Algorithm SHA256).Hash.ToLower()
}
$preflight | ConvertTo-Json -Depth 4 | Set-Content "$outDir\preflight.json"
Write-Output ("PREFLIGHT cpu_mean={0:N2}% free_mib={1:N1}" -f $cpuMean, $freeMiB)
if ($cpuMean -gt 15) { throw "Host CPU too busy: $cpuMean%" }
if ($freeMiB -lt 4096) { throw "Host free memory too low: $freeMiB MiB" }

# Record whether any hardware counter CLI is present
$hwTools = [ordered]@{
    AMDuProfCLI = [bool](Get-Command AMDuProfCLI -ErrorAction SilentlyContinue)
    wpr = [bool](Get-Command wpr -ErrorAction SilentlyContinue)
    typeperf = [bool](Get-Command typeperf -ErrorAction SilentlyContinue)
    intel_pcm = [bool](Get-Command pcm -ErrorAction SilentlyContinue)
}
$hwTools | ConvertTo-Json | Set-Content "$outDir\hw-tools.json"

# Classical depth 16 JFR (DebugNonSafepoints mandatory for accurate JIT attribution)
$cStart = (Get-Date).ToUniversalTime().ToString('o')
Write-Output "START classical jfr $cStart"
$ErrorActionPreference = 'Continue'
$cOut = & java --add-modules jdk.incubator.vector `
    -XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints `
    "-XX:StartFlightRecording=filename=$outDir\classical-d16.jfr,settings=profile,jdk.ExecutionSample#period=1ms" `
    -jar $jar --bench-raw 16 --bench-timing 2>&1
$cExit = $LASTEXITCODE
$cEnd = (Get-Date).ToUniversalTime().ToString('o')
$cOut | Set-Content "$outDir\classical-d16-bench.txt"
Write-Output "END classical jfr $cEnd exit=$cExit"
if ($cExit -ne 0) { throw "Classical JFR exited $cExit" }
$cOut | Select-Object -Last 6 | Write-Output

# NNUE (Empyrean I) depth 16 JFR
$nStart = (Get-Date).ToUniversalTime().ToString('o')
Write-Output "START nnue jfr $nStart"
$nOut = & java --add-modules jdk.incubator.vector `
    -XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints `
    "-XX:StartFlightRecording=filename=$outDir\nnue-d16.jfr,settings=profile,jdk.ExecutionSample#period=1ms" `
    -jar $jar --bench-raw 16 --bench-timing --eval-type NNUE 2>&1
$nExit = $LASTEXITCODE
$nEnd = (Get-Date).ToUniversalTime().ToString('o')
$nOut | Set-Content "$outDir\nnue-d16-bench.txt"
Write-Output "END nnue jfr $nEnd exit=$nExit"
if ($nExit -ne 0) { throw "NNUE JFR exited $nExit" }
$nOut | Select-Object -Last 6 | Write-Output

$meta = [ordered]@{
    classical_start = $cStart
    classical_end = $cEnd
    classical_jfr_sha256 = (Get-FileHash "$outDir\classical-d16.jfr" -Algorithm SHA256).Hash.ToLower()
    classical_jfr_bytes = (Get-Item "$outDir\classical-d16.jfr").Length
    nnue_start = $nStart
    nnue_end = $nEnd
    nnue_jfr_sha256 = (Get-FileHash "$outDir\nnue-d16.jfr" -Algorithm SHA256).Hash.ToLower()
    nnue_jfr_bytes = (Get-Item "$outDir\nnue-d16.jfr").Length
}
$meta | ConvertTo-Json | Set-Content "$outDir\meta.json"
Write-Output "SLICE1_JFR_DONE"
