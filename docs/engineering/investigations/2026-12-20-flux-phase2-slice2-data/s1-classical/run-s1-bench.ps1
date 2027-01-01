$ErrorActionPreference = 'Stop'
Set-Location 'C:\tmp\vex-flux2-545'
New-Item -ItemType Directory -Force -Path 's1-bench' | Out-Null

Write-Output ("START_S1_CLASSICAL " + (Get-Date).ToUniversalTime().ToString('o'))
& 'C:\tmp\vex-flux2-545\bin\native-bench-pairs.ps1' `
    -Variants 'C:\tmp\vex-flux2-545\s1-bench\variants-classical.json' `
    -OutDir 'C:\tmp\vex-flux2-545\s1-bench\out-classical' `
    -Pairs 7 -Depth 13 -MinFreeMiB 4096
Write-Output ("END_S1_CLASSICAL " + (Get-Date).ToUniversalTime().ToString('o'))

Write-Output ("START_S1_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
& 'C:\tmp\vex-flux2-545\bin\native-bench-pairs.ps1' `
    -Variants 'C:\tmp\vex-flux2-545\s1-bench\variants-nnue.json' `
    -OutDir 'C:\tmp\vex-flux2-545\s1-bench\out-nnue' `
    -Pairs 7 -Depth 13 -MinFreeMiB 4096
Write-Output ("END_S1_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
Write-Output "S1_BENCH_ALL_DONE"
