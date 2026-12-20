$ErrorActionPreference = 'Stop'
Set-Location 'C:\tmp\vex-flux2-545'
Write-Output ("START_D16_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
& 'C:\tmp\vex-flux2-545\bin\native-bench-pairs.ps1' `
    -Variants 'C:\tmp\vex-flux2-545\s1-bench\variants-d16-nnue.json' `
    -OutDir 'C:\tmp\vex-flux2-545\s1-bench\out-nnue-d16' `
    -Pairs 5 -Depth 16 -MinFreeMiB 4096
Write-Output ("END_D16_NNUE " + (Get-Date).ToUniversalTime().ToString('o'))
Write-Output "D16_NNUE_DONE"
