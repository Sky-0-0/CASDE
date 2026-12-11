if (-not (Get-Command uv -EA SilentlyContinue)) {
    if ($IsWindows) { irm https://astral.sh/uv/install.ps1 | iex } else { curl -sSf https://astral.sh/uv/install.sh | sh }
    $env:Path = "$env:HOME/.local/bin;$env:LOCALAPPDATA\bin;$env:Path"
}

uv venv .venv --prompt CASDE --python 3.14 --allow-existing

$C, $G, $N = switch ($true) {
    $IsWindows { (Get-CimInstance Win32_Processor).Name.Trim(); (Get-CimInstance Win32_VideoController).Name.Trim(); (Get-PnpDevice -PresentOnly -EA SilentlyContinue | Where-Object FriendlyName -match 'NPU|AI Boost|Neural').FriendlyName.Trim(); break }
    $IsLinux { ((Get-Content /proc/cpuinfo -EA SilentlyContinue | Select-String 'model name' | Select-Object -First 1) -replace '^.*:\s*', '').Trim(); ((lspci 2>$null | Select-String 'VGA|3D|Display') -replace '^[^:]+:\s*', '').Trim(); ((lspci 2>$null | Select-String 'Accelerator|Neural|NPU|AI Boost') -replace '^[^:]+:\s*', '').Trim(); break }
    $IsMacOS { (sysctl -n machdep.cpu.brand_string 2>$null).Trim(); ((system_profiler SPDisplaysDataType 2>$null | Select-String 'Chipset Model:') -replace '^\s*Chipset Model:\s*', '').Trim(); $null; break }
}

uv sync
Write-Host "`nEnvironment instantiated`n  CPU: $($C -join ', ')$(if ($G) { "`n  GPU: $($G -join ', ')" })$(if ($N) { "`n  NPU: $($N -join ', ')" })"
