# Native benchmark of one build: --bench-raw 13 (no timers inside the search) and --bench 13 (the form of the regression gate), one process a run,
# seven rounds in rotating order for both evaluators. The moves made are counted in runs of their own, which are not timed for the result.
$ErrorActionPreference = 'Stop'
$b = $PSScriptRoot
Set-Location $b
$java = "$env:JAVA\bin\java.exe"
$sha = (Get-FileHash develop.jar -Algorithm SHA256).Hash.ToLower()
$net = @('--eval-type', 'NNUE', '--eval-file', "$b\empyrean-1.nnue")
$kinds = @(
    @{ name = 'raw-classical'; app = @('--bench-raw', '13') }, @{ name = 'raw-empyrean'; app = @('--bench-raw', '13') + $net },
    @{ name = 'bench-classical'; app = @('--bench', '13') }, @{ name = 'bench-empyrean'; app = @('--bench', '13') + $net })
"start $(Get-Date -Format o)"; "jar $sha"
$cpu = Get-CimInstance Win32_Processor; $os = Get-CimInstance Win32_OperatingSystem
"cpu $($cpu.Name.Trim()), $($cpu.NumberOfCores) cores, $($cpu.NumberOfLogicalProcessors) threads"
"os $($os.Caption) $($os.Version), free memory $([int]($os.FreePhysicalMemory / 1024)) MiB"
"power plan $((powercfg /getactivescheme) -replace '.*\(|\).*')"
& $java -version 2>&1 | ForEach-Object { "java $_" }
& $java -XX:+PrintFlagsFinal -version 2>$null | Select-String 'bool UseG1GC|bool UseSerialGC|size_t MaxHeapSize|size_t InitialHeapSize|intx? UseAVX ' | ForEach-Object { "flag $(($_ -replace '\s+', ' ').Trim())" }
Remove-Item stop -ErrorAction SilentlyContinue
$load = Start-Process pwsh -ArgumentList "-NoProfile", "-File", "$b\load.ps1" -PassThru -WindowStyle Hidden
$rows = @()
for ($r = 0; $r -lt 7; $r++) {
    for ($k = 0; $k -lt 4; $k++) {
        $v = $kinds[($r + $k) % 4]; $app = $v.app
        $out = & $java --add-modules jdk.incubator.vector -jar develop.jar @app 2>&1 | Out-String
        $n = [long][regex]::Match($out, 'Nodes searched: (\d+)').Groups[1].Value
        $t = [long][regex]::Match($out, 'Time\s+: (\d+) ms').Groups[1].Value
        $p = [long][regex]::Match($out, 'NPS\s+: (\d+)').Groups[1].Value
        if (-not $n -or -not $t -or -not $p) { throw "no result: $out" }
        $rows += [ordered]@{ round = $r + 1; kind = $v.name; nodes = $n; time_ms = $t; nps = $p }
        "round $($r + 1) $($v.name) nodes $n time $t ms nps $p"
    }
}
New-Item stop | Out-Null; $load.WaitForExit()
$rows | ConvertTo-Json | Set-Content -Encoding utf8 runs.json
foreach ($v in $kinds[0], $kinds[1]) {
    $app = $v.app
    $out = & $java --add-modules jdk.incubator.vector -jar develop.jar @app --bench-node-accounting 2>&1 | Out-String
    $out | Set-Content -Encoding utf8 "accounting-$($v.name).txt"
    "$($v.name) $([regex]::Match($out, 'Node-accounting-moves:[^\r\n]*').Value)"
}
"end $(Get-Date -Format o)"
