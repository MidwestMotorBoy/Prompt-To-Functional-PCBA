# Runs every *.qui in this folder through FastCap2 (COM automation, needs an interactive desktop session) and
# writes fastcap_results.json: per file, conductor names and the capacitance matrix exactly as FastCap2 returns it.
# Same pattern as the FastHenry2 runs of 2026-11-11.  Usage:  powershell -ExecutionPolicy Bypass -File run_fc.ps1
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = @{}
foreach ($f in Get-ChildItem -Path $here -Filter *.qui | Sort-Object Name) {
    $fc = New-Object -ComObject FastCap2.Document
    $t0 = Get-Date
    $ok = $fc.Run("`"$($f.FullName)`"")
    Start-Sleep -Milliseconds 300
    # IsRunning reads false until the solve really starts; GetReturnStatus is -16384 until then
    while ($fc.IsRunning -or $fc.GetReturnStatus() -eq -16384) { Start-Sleep -Milliseconds 200; if (((Get-Date) - $t0).TotalSeconds -gt 3600) { $fc.Stop(); break } }
    $C = $fc.GetCapacitance(); $names = $fc.GetCondNames()
    $n = $names.Count; $rows = @()
    for ($i = 0; $i -lt $n; $i++) { $row = @(); for ($j = 0; $j -lt $n; $j++) { $row += [double]$C[$i, $j] }; $rows += ,$row }
    $out[$f.BaseName] = @{ ok = $ok; names = @($names); C = $rows; seconds = ((Get-Date) - $t0).TotalSeconds }
    Write-Host "$($f.Name): $n conductors, $([int]((Get-Date) - $t0).TotalSeconds) s"
    try { $fc.Quit() } catch {}
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($fc) | Out-Null
    $out | ConvertTo-Json -Depth 6 | Set-Content -Path (Join-Path $here 'fastcap_results.json')
}
