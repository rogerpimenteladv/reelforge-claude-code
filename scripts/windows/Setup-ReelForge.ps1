<#
.SYNOPSIS
  Check (and optionally install) everything ReelForge needs on Windows.

.DESCRIPTION
  Default mode only reports what is missing. Pass -Install to install
  Python 3.12 and FFmpeg through winget, create a local .venv, install
  ReelForge into it and run `reelforge doctor`.

  After installing, close and reopen Claude Code Desktop so it inherits
  the updated PATH.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1
  powershell -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
#>
[CmdletBinding()]
param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

function Get-RealPython {
    # Skip the Microsoft Store stub (...\Microsoft\WindowsApps\python.exe):
    # Get-Command finds it on a fresh Windows, but it is not Python.
    foreach ($cmd in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        if ($cmd.Source -like "*\Microsoft\WindowsApps\*") { continue }
        & $cmd.Source -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $cmd.Source }
    }
    return $null
}

function Test-Tool {
    param([string]$Name)
    if ($Name -eq "python") {
        $real = Get-RealPython
        if ($real) {
            Write-Host "[ok]      python -> $real" -ForegroundColor Green
            return $true
        }
        Write-Host "[missing] python (only the Microsoft Store stub, or older than 3.11)" -ForegroundColor Yellow
        return $false
    }
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) {
        Write-Host "[ok]      $Name -> $($cmd.Source)" -ForegroundColor Green
        return $true
    }
    Write-Host "[missing] $Name" -ForegroundColor Yellow
    return $false
}

Write-Host "ReelForge setup check" -ForegroundColor Cyan
$hasPython = (Test-Tool "python") -or (Test-Tool "py")
$hasFfmpeg = Test-Tool "ffmpeg"
$hasFfprobe = Test-Tool "ffprobe"
$hasWinget = Test-Tool "winget"

if (-not $Install) {
    if ($hasPython -and $hasFfmpeg -and $hasFfprobe) {
        Write-Host "`nEverything ReelForge needs is installed."
    } else {
        Write-Host "`nRun again with -Install to install what is missing via winget."
    }
    exit 0
}

if (-not $hasWinget) {
    throw "winget was not found. Install 'App Installer' from the Microsoft Store, then rerun."
}

if (-not $hasPython) {
    Write-Host "Installing Python 3.12..."
    winget install --id Python.Python.3.12 --exact --accept-source-agreements --accept-package-agreements
}
if (-not $hasFfmpeg -or -not $hasFfprobe) {
    Write-Host "Installing FFmpeg..."
    winget install --id Gyan.FFmpeg --exact --accept-source-agreements --accept-package-agreements
}

# Refresh PATH for this session so the freshly installed tools resolve.
$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
            [System.Environment]::GetEnvironmentVariable("Path", "User")

Push-Location $RepoRoot
try {
    if (-not (Test-Path ".venv\Scripts\python.exe")) {
        Write-Host "Creating .venv..."
        $pythonExe = Get-RealPython
        if (-not $pythonExe) {
            throw "Python 3.11+ was installed but is not on PATH yet. Close and reopen PowerShell, then rerun with -Install."
        }
        & $pythonExe -m venv .venv
    }
    & ".venv\Scripts\python.exe" -m pip install --upgrade pip
    & ".venv\Scripts\python.exe" -m pip install -e .
    Write-Host "`nRunning reelforge doctor:"
    & ".venv\Scripts\reelforge.exe" doctor
} finally {
    Pop-Location
}

Write-Host "`nDone. Close and reopen Claude Code Desktop, open this folder,"
Write-Host "and ask Claude to run /doctor, then /edit-video."
