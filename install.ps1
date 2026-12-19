# ReelForge for Claude Code - Windows installer (no admin required)
$ErrorActionPreference = "Stop"
Write-Host "ReelForge installer" -ForegroundColor Yellow

function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE). Fix the error above and rerun the installer." }
}
function Refresh-Path {
    # Merge Machine+User into the session PATH without discarding
    # session entries (venv, app injections) or adding empty entries
    # (an empty PATH entry means "current directory").
    $seen = @{}
    $parts = @()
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
function Test-Python($exe, $prefixArgs) {
    # Validate by executing: a real Microsoft Store Python passes, the
    # Store stub (opens the Store, no interpreter) does not.
    # PS 5.1 + $ErrorActionPreference=Stop turns redirected native
    # stderr (Store stub / py launcher messages) into a terminating
    # NativeCommandError. Probe under Continue + try/catch and decide
    # only by exit code, so a clean machine reaches the winget path.
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $exe @prefixArgs -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $prev
    }
}
function Get-RealPython {
    # Prefer the py launcher (works even when python is not on PATH),
    # then every python on PATH; require 3.11+ by execution.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        # Prefer 3.12/3.11 (the [transcribe] wheel range) over a newer
        # default Python that would force the core-only fallback.
        foreach ($ver in @("-3.12", "-3.11", "-3")) {
            if (Test-Python "py" @($ver)) {
                $path = & py $ver -c "import sys; print(sys.executable)"
                if ($LASTEXITCODE -eq 0 -and $path) { return $path.Trim() }
            }
        }
    }
    foreach ($cmd in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        if (Test-Python $cmd.Source @()) { return $cmd.Source }
    }
    return $null
}
function Install-WithWinget($id, $label) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget not found, so $label cannot be installed automatically. Install 'App Installer' from the Microsoft Store (or $label manually), then rerun this installer."
    }
    # Out-Host: keep winget's stdout out of this function's return value.
    winget install -e --id $id --accept-source-agreements --accept-package-agreements | Out-Host
    $exitCode = $LASTEXITCODE
    Refresh-Path
    # winget also returns non-zero when the package is already
    # installed / no upgrade applies, so a non-zero exit is only
    # tolerated by the caller AFTER it verifies the binary resolves.
    return $exitCode
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "Git not found - installing via winget (the plugin marketplace clones via Git, and the QA hook needs Git Bash)..." -ForegroundColor Cyan
    $gitExit = Install-WithWinget "Git.Git" "Git"
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host "WARNING: Git still does not resolve (winget exit $gitExit). Install Git for Windows manually before /plugin marketplace add, or that step will fail." -ForegroundColor Yellow
    }
}
$python = Get-RealPython
if (-not $python) {
    Write-Host "Missing Python 3.11+ - installing via winget..." -ForegroundColor Cyan
    $wingetExit = Install-WithWinget "Python.Python.3.12" "Python 3.12"
    $python = Get-RealPython
    if (-not $python) {
        throw "Python 3.11+ still does not resolve after winget (exit $wingetExit). Close and reopen PowerShell, then rerun the installer; if it persists, install Python 3.12 manually and rerun."
    }
    if ($wingetExit -ne 0) { Write-Host "Python already present (winget exit $wingetExit); continuing because a real Python 3.11+ resolves." }
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Write-Host "Missing FFmpeg/FFprobe - installing via winget (once)..." -ForegroundColor Cyan
    $wingetExit = Install-WithWinget "Gyan.FFmpeg" "FFmpeg"
    $missing = @(@("ffmpeg", "ffprobe") | Where-Object { -not (Get-Command $_ -ErrorAction SilentlyContinue) })
    if ($missing.Count -gt 0) {
        throw "FFmpeg install did not provide $($missing -join ' and ') on PATH (winget exit $wingetExit). Close and reopen PowerShell, then rerun the installer; if it persists, install FFmpeg manually so ffmpeg and ffprobe are on PATH."
    }
    if ($wingetExit -ne 0) { Write-Host "FFmpeg already present (winget exit $wingetExit); continuing because ffmpeg and ffprobe resolve." }
}
# Python 3.11-3.12 is the supported range for the [transcribe] extra
# (faster-whisper wheels). A newer Python is NOT rejected: try the
# extra, and if it cannot install, fall back to the core package with
# a clear warning instead of aborting the whole install.
$pyVersion = (& $python -c "import sys; print('{0}.{1}'.format(sys.version_info.major, sys.version_info.minor))").Trim()
# Best-effort: PS 5.1 turns redirected native stderr into a terminating
# NativeCommandError under Stop, so probe under Continue like Test-Python.
$prevEAP = $ErrorActionPreference
try { $ErrorActionPreference = "Continue"; & $python -m ensurepip --upgrade 2>$null | Out-Null }
catch { } finally { $ErrorActionPreference = $prevEAP }
$pipArgs = @("-m", "pip", "install", "--upgrade")
if (-not $env:VIRTUAL_ENV) { $pipArgs += "--user" }
# Pin to this plugin's version so CLI and plugin cannot skew; if the
# pin is not on PyPI yet, fall back to latest with a clear warning.
& $python @pipArgs "reelforge-claude-code[transcribe]==6.4.21"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Pinned 6.4.21 not installable yet; trying latest [transcribe]..." -ForegroundColor Yellow
    & $python @pipArgs "reelforge-claude-code[transcribe]"
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: reelforge-claude-code[transcribe] could not be installed on Python $pyVersion." -ForegroundColor Yellow
    Write-Host "Installing the core package instead: editing/rendering works, but transcription" -ForegroundColor Yellow
    Write-Host "(faster-whisper) will be UNAVAILABLE until the extra is installed on Python 3.11-3.12." -ForegroundColor Yellow
    & $python @pipArgs "reelforge-claude-code==6.4.21"
    if ($LASTEXITCODE -ne 0) { & $python @pipArgs reelforge-claude-code }
    Assert-LastExit "pip install reelforge-claude-code (core fallback)"
}
# pip --user puts reelforge.exe in the user Scripts folder, which is often
# NOT on PATH: add it persistently (user scope) and to this session.
if ($env:VIRTUAL_ENV) {
    # Installed into the venv (no --user): its Scripts dir is where
    # reelforge.exe is, and it must NOT be persisted to the user PATH
    # (a deleted venv would leave a phantom entry).
    $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts'))").Trim()
    Write-Host "Installed into the active venv ($scripts); not persisting it to the user PATH." -ForegroundColor Yellow
} else {
    $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))").Trim()
    $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
    if (-not $userPath) { $userPath = "" }
    $norm = { param($e) $e.Trim().TrimEnd("\").ToLower() }
    if (-not (@($userPath -split ";") | Where-Object { $_ -and (& $norm $_) -eq (& $norm $scripts) })) {
        # An empty user PATH must not produce a leading ";" (empty entry
        # means "current directory").
        $newUserPath = if ($userPath.TrimEnd(";")) { $userPath.TrimEnd(";") + ";" + $scripts } else { $scripts }
        [System.Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
        Write-Host "Added $scripts to your user PATH (persistent)." -ForegroundColor Cyan
    }
}
if ($env:Path -notlike "*$scripts*") { $env:Path += ";" + $scripts }
if (-not (Get-Command reelforge -ErrorAction SilentlyContinue)) {
    throw "reelforge was installed to $scripts but does not resolve on PATH. Open a new PowerShell and run: reelforge doctor"
}
reelforge doctor
Assert-LastExit "reelforge doctor"
Write-Host "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)." -ForegroundColor Yellow
Write-Host "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code" -ForegroundColor Yellow
Write-Host "then:                 /plugin install reelforge-claude-code@reelforge" -ForegroundColor Yellow
Write-Host "(Plugin commands are namespaced: /reelforge-claude-code:doctor, /reelforge-claude-code:onboard.)" -ForegroundColor Yellow
Write-Host "Codex Desktop (no plugin): in your own project, register the MCP server globally with:" -ForegroundColor Yellow
Write-Host "  codex mcp add reelforge -- reelforge mcp" -ForegroundColor Yellow
Write-Host "and copy AGENTS.md from the repo clone into your project (or open the clone itself, where .codex/config.toml already registers it)." -ForegroundColor Yellow
Write-Host "Then open Claude Code Desktop or Codex Desktop in your project folder and choose mode 1, 2 or 3." -ForegroundColor Green
