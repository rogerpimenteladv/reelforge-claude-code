# ReelForge for Claude Code - Windows installer (no admin required)
$ErrorActionPreference = "Stop"
Write-Host "ReelForge installer" -ForegroundColor Yellow

function Get-RealPython {
    # A fresh Windows has only the Microsoft Store stub at
    # ...\Microsoft\WindowsApps\python.exe: Get-Command finds it, but it is
    # not Python (it opens the Store). Skip it, and require 3.11+.
    foreach ($cmd in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        if ($cmd.Source -like "*\Microsoft\WindowsApps\*") { continue }
        & $cmd.Source -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $cmd.Source }
    }
    return $null
}

$python = Get-RealPython
if (-not $python) {
    Write-Host "Missing Python 3.11+ - installing via winget..." -ForegroundColor Cyan
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
}
foreach ($tool in @("ffmpeg", "ffprobe")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Missing $tool - installing via winget..." -ForegroundColor Cyan
        winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
    }
}
# Refresh PATH so tools winget just installed resolve in this session.
$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
            [System.Environment]::GetEnvironmentVariable("Path", "User")
$python = Get-RealPython
if (-not $python) {
    throw "Python 3.11+ was installed but is not on PATH yet. Close and reopen PowerShell, then rerun the installer."
}
& $python -m pip install --user --upgrade reelforge-claude-code
$env:Path += ";" + (& $python -c "import site; print(site.getusersitepackages().replace('site-packages', 'Scripts'))")
& $python -m reelforge doctor
Write-Host "Done. Open Claude Code Desktop or Codex Desktop in your project folder and choose mode 1, 2 or 3." -ForegroundColor Green
