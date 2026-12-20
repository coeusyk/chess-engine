$ErrorActionPreference = 'Stop'
Set-Location 'C:\tmp\vex-flux2-545'
Write-Output ("START_S2_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
& 'C:\tmp\vex-flux2-545\bin\native-bench-pairs.ps1' `
    -Variants 'C:\tmp\vex-flux2-545\s2-bench\variants-s2-nnue.json' `
    -OutDir 'C:\tmp\vex-flux2-545\s2-bench\out-nnue-s2' `
    -Pairs 7 -Depth 13 -MinFreeMiB 4096
Write-Output ("END_S2_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
Write-Output "S2_NNUE_DONE"
