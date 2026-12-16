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

function Test-Tool {
    param([string]$Name)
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
        python -m venv .venv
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
