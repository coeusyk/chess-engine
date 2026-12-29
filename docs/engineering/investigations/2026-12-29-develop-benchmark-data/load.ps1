# Beside the benchmark: every five seconds the clock and the load of the processor and the four busiest processes other than java. Ends with the file `stop`.
$b = $PSScriptRoot
while (-not (Test-Path "$b\stop")) {
    $c = (Get-Counter '\Processor Information(_Total)\% Processor Performance', '\Processor(_Total)\% Processor Time', '\Process(*)\% Processor Time' -ErrorAction SilentlyContinue).CounterSamples
    $p = $c | Where-Object { $_.Path -like '*\process(*' -and $_.InstanceName -notin '_total', 'idle', 'java' } | Sort-Object CookedValue -Descending | Select-Object -First 4 | ForEach-Object { "$($_.InstanceName)=$([math]::Round($_.CookedValue, 1))" }
    "$(Get-Date -Format o) clock=$([math]::Round($c[0].CookedValue, 1)) load=$([math]::Round($c[1].CookedValue, 1)) $($p -join ' ')" | Add-Content "$b\load.txt"
    Start-Sleep -Seconds 4
}
