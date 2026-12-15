# Hotel Ops MCP installer for Windows.
# Run in PowerShell:
#   irm https://raw.githubusercontent.com/dhruvin-panchal/hotel-ops-mcp/main/scripts/install-windows.ps1 | iex
#
# It installs uv, creates a reports folder with hotel-ops.toml, connects hotel-ops to
# Claude Desktop (backing up your config first) and opens the one-click choiceADVANTAGE button page.

& {
    $ErrorActionPreference = 'Stop'
    $repo = 'https://github.com/dhruvin-panchal/hotel-ops-mcp'
    $raw = 'https://raw.githubusercontent.com/dhruvin-panchal/hotel-ops-mcp/main'
    $source = "$repo/archive/refs/heads/main.zip"
    Write-Host ''
    Write-Host 'Hotel Ops MCP setup' -ForegroundColor Cyan

    $default = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'hotel-reports'
    $reports = Read-Host "Reports folder [$default]"
    if (-not $reports) { $reports = $default }
    New-Item -ItemType Directory -Force -Path $reports | Out-Null

    $toml = Join-Path $reports 'hotel-ops.toml'
    if (-not (Test-Path $toml)) {
        $name = Read-Host 'Hotel name'
        $rooms = Read-Host 'Total rooms'
        $text = @"
# Facts about your hotel for the Hotel Ops tools. This file stays on your computer.

[property]
name = "$($name -replace '"', '')"
total_rooms = $([int]$rooms)
check_in_time = "3:00 PM"
check_out_time = "11:00 AM"

[amenities]
# breakfast = "Free hot breakfast, 6:30-9:30 AM"

[import]
# New exports named hotel-ops-*.csv are picked up from here automatically.
from = "~/Downloads"
"@
        [IO.File]::WriteAllText($toml, $text, (New-Object System.Text.UTF8Encoding $false))
        Write-Host "  created $toml"
    } else {
        Write-Host "  keeping existing $toml"
    }

    Write-Host '1/4 Installing uv if needed...'
    $uvx = Join-Path $env:USERPROFILE '.local\bin\uvx.exe'
    if (-not (Test-Path $uvx)) {
        powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    }
    if (-not (Test-Path $uvx)) { throw "uv did not install at $uvx" }

    Write-Host '2/4 Connecting hotel-ops to Claude Desktop...'
    $candidates = @(Join-Path $env:APPDATA 'Claude\claude_desktop_config.json')
    $pkgs = Join-Path $env:LOCALAPPDATA 'Packages'
    if (Test-Path $pkgs) {
        $candidates += Get-ChildItem $pkgs -Directory -Filter 'Claude_*' -ErrorAction SilentlyContinue |
            ForEach-Object { Join-Path $_.FullName 'LocalCache\Roaming\Claude\claude_desktop_config.json' }
    }
    $existing = @($candidates | Where-Object { Test-Path $_ })
    if ($existing.Count -eq 0) { $existing = @($candidates[0]) }
    $utf8 = New-Object System.Text.UTF8Encoding $false
    foreach ($config in $existing) {
        New-Item -ItemType Directory -Force -Path (Split-Path $config) | Out-Null
        $json = if (Test-Path $config) { [IO.File]::ReadAllText($config) } else { '' }
        if ($json.Trim()) { Copy-Item $config "$config.backup-before-hotel-ops" -Force } else { $json = '{}' }
        $obj = $json | ConvertFrom-Json
        if (-not $obj.PSObject.Properties['mcpServers']) {
            $obj | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{})
        }
        $server = [pscustomobject]@{
            command = $uvx
            args    = @('--refresh-package', 'hotel-ops-mcp', '--from', $source, 'hotel-ops-mcp', '--reports', $reports)
        }
        $obj.mcpServers | Add-Member -NotePropertyName 'hotel-ops' -NotePropertyValue $server -Force
        [IO.File]::WriteAllText($config, ($obj | ConvertTo-Json -Depth 32), $utf8)
        Write-Host "  updated $config"
    }

    Write-Host '3/4 Checking the reports folder...'
    & $uvx --from $source hotel-ops-mcp --reports $reports --check

    Write-Host '4/4 Opening the one-click choiceADVANTAGE button page...'
    $page = Join-Path $reports 'Install the Hotel Ops button.html'
    Invoke-WebRequest "$raw/scripts/hotel-ops-button.html" -OutFile $page -UseBasicParsing
    Start-Process $page

    Write-Host ''
    Write-Host 'DONE. Quit Claude Desktop from its tray icon (right-click > Quit) and open it again.' -ForegroundColor Green
}
