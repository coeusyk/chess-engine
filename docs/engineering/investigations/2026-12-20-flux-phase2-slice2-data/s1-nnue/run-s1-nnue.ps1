$ErrorActionPreference = 'Stop'
Set-Location 'C:\tmp\vex-flux2-545'
Write-Output ("START_S1_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
& 'C:\tmp\vex-flux2-545\bin\native-bench-pairs.ps1' `
    -Variants 'C:\tmp\vex-flux2-545\s1-bench\variants-nnue-focused.json' `
    -OutDir 'C:\tmp\vex-flux2-545\s1-bench\out-nnue-s1' `
    -Pairs 7 -Depth 13 -MinFreeMiB 4096
Write-Output ("END_S1_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
Write-Output "S1_NNUE_DONE"
