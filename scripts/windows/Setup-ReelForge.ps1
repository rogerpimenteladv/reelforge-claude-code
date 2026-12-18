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
    # Validate by executing (real Store Python passes, the stub does not).
    # Prefer the py launcher: it finds Python even without PATH entries.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $path = & py -3 -c "import sys; print(sys.executable)"
            if ($LASTEXITCODE -eq 0 -and $path) { return $path.Trim() }
        }
    }
    foreach ($cmd in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        & $cmd.Source -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $cmd.Source }
    }
    return $null
}
function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE); see the output above." }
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
$hasPython = Test-Tool "python"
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

if ((-not $hasPython -or -not $hasFfmpeg -or -not $hasFfprobe) -and -not $hasWinget) {
    throw "winget was not found and something is missing. Install 'App Installer' from the Microsoft Store (or Python/FFmpeg manually), then rerun."
}

if (-not $hasPython) {
    Write-Host "Installing Python 3.12..."
    winget install --id Python.Python.3.12 --exact --accept-source-agreements --accept-package-agreements
    Assert-LastExit "winget install Python"
}
if (-not $hasFfmpeg -or -not $hasFfprobe) {
    Write-Host "Installing FFmpeg..."
    winget install --id Gyan.FFmpeg --exact --accept-source-agreements --accept-package-agreements
    Assert-LastExit "winget install FFmpeg"
}

# Refresh PATH for this session so the freshly installed tools resolve.
$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
            [System.Environment]::GetEnvironmentVariable("Path", "User")

Push-Location $RepoRoot
try {
    $venvOk = $false
    if (Test-Path ".venv\Scripts\python.exe") {
        & ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        $venvOk = ($LASTEXITCODE -eq 0)
        if (-not $venvOk) {
            Write-Host "Existing .venv is broken or Python < 3.11 - recreating it..."
            Remove-Item -Recurse -Force ".venv"
        }
    }
    if (-not $venvOk) {
        Write-Host "Creating .venv..."
        $pythonExe = Get-RealPython
        if (-not $pythonExe) {
            throw "Python 3.11+ was installed but is not on PATH yet. Close and reopen PowerShell, then rerun with -Install."
        }
        & $pythonExe -m venv .venv
        Assert-LastExit "python -m venv .venv"
    }
    & ".venv\Scripts\python.exe" -m pip install --upgrade pip
    Assert-LastExit "pip upgrade"
    & ".venv\Scripts\python.exe" -m pip install -e .
    Assert-LastExit "pip install -e ."
    Write-Host "`nRunning reelforge doctor:"
    & ".venv\Scripts\reelforge.exe" doctor
    Assert-LastExit "reelforge doctor"
} finally {
    Pop-Location
}

Write-Host "`nDone. The CLI lives in .venv\Scripts\reelforge.exe; the plugin commands call plain 'reelforge',"
Write-Host "so either add .venv\Scripts to your PATH or also run install.ps1 (pip --user + persistent PATH)."
Write-Host "Close and reopen Claude Code Desktop, open this folder, and ask Claude to run"
Write-Host "/doctor then /edit-video (inside this clone), or /reelforge-claude-code:doctor"
Write-Host "and /reelforge-claude-code:onboard when installed as a plugin."
