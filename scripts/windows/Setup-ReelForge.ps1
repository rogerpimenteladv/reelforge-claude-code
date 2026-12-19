<#
.SYNOPSIS
  Check (and optionally install) everything ReelForge needs on Windows.

.DESCRIPTION
  Default mode only reports what is missing. Pass -Install to install
  Python 3.12, FFmpeg and Git through winget, create a local .venv, install
  ReelForge into it (with the [transcribe] extra when it can install,
  core-only with a warning otherwise) and run `reelforge doctor`.
  Run this from a clone of the repo, never from the Claude Code plugin
  cache (use the plugin-root install.ps1 there instead).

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

# Refuse to run inside the Claude Code plugin cache: an editable
# install + .venv there is wiped/replaced on plugin updates and the
# plugin commands call plain 'reelforge' from PATH, not this venv.
# The plugin-root install.ps1 is the supported path there.
$normalizedRoot = ($RepoRoot.Path -replace "/", "\").ToLowerInvariant()
if ($normalizedRoot -match "\\\.claude\\plugins\\cache(\\|$)") {
    throw "This copy of ReelForge is inside the Claude Code plugin cache ($($RepoRoot.Path)), so an editable .venv install here would be lost on plugin updates. Run the plugin-root installer instead: powershell -ExecutionPolicy Bypass -File `"$($RepoRoot.Path)\install.ps1`""
}

function Test-PythonExe($exe, $prefixArgs) {
    # PS 5.1 + Stop turns redirected native stderr into a terminating
    # error; probe under Continue and decide only by exit code.
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $exe @prefixArgs -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false } finally { $ErrorActionPreference = $prev }
}
function Get-RealPython {
    # Validate by executing (real Store Python passes, the stub does not).
    # Prefer the py launcher: it finds Python even without PATH entries.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        # Prefer 3.12/3.11 (the [transcribe] wheel range) over a newer
        # default Python that would force the core-only fallback.
        foreach ($ver in @("-3.12", "-3.11", "-3")) {
            if (Test-PythonExe "py" @($ver)) {
                $path = & py $ver -c "import sys; print(sys.executable)"
                if ($LASTEXITCODE -eq 0 -and $path) { return $path.Trim() }
            }
        }
    }
    foreach ($cmd in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        if (Test-PythonExe $cmd.Source @()) { return $cmd.Source }
    }
    return $null
}
function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE); see the output above." }
}
function Refresh-Path {
    $seen = @{}; $parts = @()
    foreach ($chunk in @($env:Path,
            [System.Environment]::GetEnvironmentVariable("Path", "Machine"),
            [System.Environment]::GetEnvironmentVariable("Path", "User"))) {
        foreach ($entry in ($chunk -split ";")) {
            $e = $entry.Trim().TrimEnd("\")
            if ($e -and -not $seen.ContainsKey($e.ToLower())) {
                $seen[$e.ToLower()] = $true; $parts += $entry.Trim()
            }
        }
    }
    $env:Path = $parts -join ";"
}
function Install-WithWinget($id, $label, $scope, $verifyCommand) {
    # Same contract as install.ps1: winget also returns non-zero when
    # the package is already installed / no upgrade applies, so the
    # caller tolerates a non-zero exit only after verifying the
    # binary actually resolves on the refreshed PATH.
    # Out-Host: keep winget's stdout out of this function's return value.
    $wingetArgs = @("install", "--id", $id, "--exact",
        "--accept-source-agreements", "--accept-package-agreements")
    if ($scope) { $wingetArgs += @("--scope", $scope) }
    winget @wingetArgs | Out-Host
    $exitCode = $LASTEXITCODE
    Refresh-Path
    if ($scope -and $exitCode -ne 0 -and $verifyCommand -and
        -not (Get-Command $verifyCommand -ErrorAction SilentlyContinue)) {
        Write-Host "winget --scope $scope did not provide $label (exit $exitCode); retrying without a scope..." -ForegroundColor Yellow
        winget install --id $id --exact --accept-source-agreements --accept-package-agreements | Out-Host
        $exitCode = $LASTEXITCODE
        Refresh-Path
    }
    return $exitCode
}
function Get-PythonVersion($exe) {
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $out = & $exe -c "import sys; print('{0}.{1}'.format(sys.version_info.major, sys.version_info.minor))" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { return "$out".Trim() }
    } catch { } finally { $ErrorActionPreference = $prev }
    return $null
}

function Test-Tool {
    param([string]$Name)
    if ($Name -eq "python") {
        $real = Get-RealPython
        if ($real) {
            $ver = Get-PythonVersion $real
            Write-Host "[ok]      python $ver -> $real" -ForegroundColor Green
            if ($ver -and [version]$ver -gt [version]"3.12") {
                Write-Host "          WARNING: Python $ver is newer than 3.12; the .venv will use it and the" -ForegroundColor Yellow
                Write-Host "          [transcribe] extra (faster-whisper wheels) may not install. Prefer 3.12/3.11." -ForegroundColor Yellow
            }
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
$hasGit = Test-Tool "git"
$hasWinget = Test-Tool "winget"
if (-not $hasGit) {
    Write-Host "          Git is required: the plugin marketplace clones via Git and the QA hook needs Git Bash." -ForegroundColor Yellow
}
if ($env:VIRTUAL_ENV) {
    Write-Host "NOTE: a virtualenv is active ($env:VIRTUAL_ENV); Setup uses this clone's own .venv and ignores it." -ForegroundColor Yellow
}
$incomplete = @()

if (-not $Install) {
    if ($hasPython -and $hasFfmpeg -and $hasFfprobe -and $hasGit) {
        Write-Host "`nEverything ReelForge needs is installed."
        exit 0
    }
    Write-Host "`nINCOMPLETE: something above is missing. Run again with -Install to install it via winget."
    exit 2
}

if ((-not $hasPython -or -not $hasFfmpeg -or -not $hasFfprobe -or -not $hasGit) -and -not $hasWinget) {
    throw "winget was not found and something is missing. Install 'App Installer' from the Microsoft Store (or Python/FFmpeg/Git manually), then rerun."
}
if (-not $hasGit) {
    Write-Host "Installing Git..."
    $wingetExit = Install-WithWinget "Git.Git" "Git" "user" "git"
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host "WARNING: Git still does not resolve (winget exit $wingetExit)." -ForegroundColor Yellow
        $incomplete += "Git does not resolve: /plugin marketplace add and the QA hook (Git Bash) will fail until Git for Windows is installed."
    }
}

if (-not $hasPython) {
    Write-Host "Installing Python 3.12..."
    $wingetExit = Install-WithWinget "Python.Python.3.12" "Python 3.12"
    if (-not (Get-RealPython)) {
        throw "Python 3.11+ still does not resolve after winget (exit $wingetExit). Close and reopen PowerShell, then rerun with -Install; if it persists, install Python 3.12 manually and rerun."
    }
    if ($wingetExit -ne 0) { Write-Host "Python already present (winget exit $wingetExit); continuing because a real Python 3.11+ resolves." }
}
if (-not $hasFfmpeg -or -not $hasFfprobe) {
    Write-Host "Installing FFmpeg..."
    $wingetExit = Install-WithWinget "Gyan.FFmpeg" "FFmpeg"
    $missing = @(@("ffmpeg", "ffprobe") | Where-Object { -not (Get-Command $_ -ErrorAction SilentlyContinue) })
    if ($missing.Count -gt 0) {
        throw "FFmpeg install did not provide $($missing -join ' and ') on PATH (winget exit $wingetExit). Close and reopen PowerShell, then rerun with -Install; if it persists, install FFmpeg manually so ffmpeg and ffprobe are on PATH."
    }
    if ($wingetExit -ne 0) { Write-Host "FFmpeg already present (winget exit $wingetExit); continuing because ffmpeg and ffprobe resolve." }
}

Push-Location $RepoRoot
try {
    $venvOk = $false
    if (Test-Path ".venv\Scripts\python.exe") {
        $venvOk = Test-PythonExe ".venv\Scripts\python.exe" @()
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
    $venvVer = Get-PythonVersion ".venv\Scripts\python.exe"
    if ($venvVer -and [version]$venvVer -gt [version]"3.12") {
        Write-Host "WARNING: this .venv uses Python $venvVer (> 3.12); the [transcribe] extra may not" -ForegroundColor Yellow
        Write-Host "install (faster-whisper wheels). Delete .venv and rerun with Python 3.12/3.11 for transcription." -ForegroundColor Yellow
    }
    # Upgrade pip ONLY when absent or older than 23; ensurepip failure
    # is propagated, never swallowed.
    $prevEAP = $ErrorActionPreference
    try { $ErrorActionPreference = "Continue"; $pipOut = & ".venv\Scripts\python.exe" -m pip --version 2>$null; $pipExit = $LASTEXITCODE }
    catch { $pipExit = 1 } finally { $ErrorActionPreference = $prevEAP }
    $pipMajor = $null
    if ($pipExit -eq 0 -and "$pipOut" -match "^pip (\d+)\.\d+") { $pipMajor = [int]$Matches[1] }
    if ($null -eq $pipMajor) {
        & ".venv\Scripts\python.exe" -m ensurepip --upgrade
        Assert-LastExit "ensurepip (pip was missing in .venv)"
        $pipOut = & ".venv\Scripts\python.exe" -m pip --version
        Assert-LastExit "pip --version after ensurepip"
        if ("$pipOut" -match "^pip (\d+)\.\d+") { $pipMajor = [int]$Matches[1] }
    }
    if ($null -ne $pipMajor -and $pipMajor -lt 23) {
        & ".venv\Scripts\python.exe" -m pip install --upgrade pip
        Assert-LastExit "pip upgrade"
    }
    & ".venv\Scripts\python.exe" -m pip install -e ".[transcribe]"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "WARNING: the [transcribe] extra could not be installed in this .venv." -ForegroundColor Yellow
        Write-Host "Installing the core package instead: editing/rendering works, but transcription" -ForegroundColor Yellow
        Write-Host "(faster-whisper) will be UNAVAILABLE until the extra installs (Python 3.11-3.12)." -ForegroundColor Yellow
        $incomplete += "Transcription extra ([transcribe]/faster-whisper) not installed in .venv; core package only."
        & ".venv\Scripts\python.exe" -m pip install -e .
        Assert-LastExit "pip install -e . (core fallback)"
    }
    Write-Host "`nRunning reelforge doctor:"
    & ".venv\Scripts\reelforge.exe" doctor
    Assert-LastExit "reelforge doctor"
} finally {
    Pop-Location
}

Write-Host "`nDone. The CLI lives in .venv\Scripts\reelforge.exe; the plugin commands call plain 'reelforge',"
Write-Host "so either add .venv\Scripts to your PATH or also run install.ps1 (pip --user + persistent PATH)."
Write-Host "Close and reopen Claude Code Desktop and open this folder. Inside this clone the"
Write-Host "short form works: /edit-video. For the ReelForge check use the namespaced"
Write-Host "/reelforge-claude-code:doctor (plain /doctor is Claude Code's built-in diagnostic,"
Write-Host "NOT ReelForge), and /reelforge-claude-code:onboard for first-run onboarding."
if ($incomplete.Count -gt 0) {
    Write-Host "`nINCOMPLETE SETUP - ReelForge works, but these items still need attention:" -ForegroundColor Yellow
    foreach ($item in $incomplete) { Write-Host "  - $item" -ForegroundColor Yellow }
    exit 2
}
