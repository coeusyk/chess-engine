# Stage 1 of local Syzygy on native Windows: the engine check with the official tables, the cost of ranking the root, and ordinary search.
$ErrorActionPreference = 'Continue'
$n = $PSScriptRoot
Set-Location $n
$env:JAVA = "$env:JAVA\bin\java.exe"
"start $(Get-Date -Format o)"
& $env:VEX_PYTHON_WIN -I "$n\syzygy_check.py" "$n\stage1.jar" "$n\tables" "$n\syzygy-positions.json" "$n\out" "$n\empyrean-1.nnue"
"check exit $LASTEXITCODE"
& $env:JAVA --add-modules jdk.incubator.vector -cp "$n\stage1.jar" "$n\SyzygyCost.java" "$n\tables" "$n\fens.txt"
"cost exit $LASTEXITCODE"
& $env:VEX_PYTHON_WIN -I "$n\ordinary_search.py" "$n\stage1.jar" "$n\tables" "$n\bench31.fen" "$n\empyrean-1.nnue"
"ordinary exit $LASTEXITCODE"
"end $(Get-Date -Format o)"
