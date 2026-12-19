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
function Install-WithWinget($id, $label, $scope, $verifyCommand) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget not found, so $label cannot be installed automatically. Install 'App Installer' from the Microsoft Store (or $label manually), then rerun this installer."
    }
    # Out-Host: keep winget's stdout out of this function's return value.
    $wingetArgs = @("install", "-e", "--id", $id,
        "--accept-source-agreements", "--accept-package-agreements")
    if ($scope) { $wingetArgs += @("--scope", $scope) }
    winget @wingetArgs | Out-Host
    $exitCode = $LASTEXITCODE
    Refresh-Path
    if ($scope -and $exitCode -ne 0 -and $verifyCommand -and
        -not (Get-Command $verifyCommand -ErrorAction SilentlyContinue)) {
        # --scope user is not supported by every package/installer:
        # retry once without a scope before giving up on $label.
        Write-Host "winget --scope $scope did not provide $label (exit $exitCode); retrying without a scope..." -ForegroundColor Yellow
        winget install -e --id $id --accept-source-agreements --accept-package-agreements | Out-Host
        $exitCode = $LASTEXITCODE
        Refresh-Path
    }
    # winget also returns non-zero when the package is already
    # installed / no upgrade applies, so a non-zero exit is only
    # tolerated by the caller AFTER it verifies the binary resolves.
    return $exitCode
}

function Test-ToolRuns($name, $versionArgs) {
    # Existence is not enough: a broken shim/stub on PATH passes
    # Get-Command but fails when run. Validate by executing --version.
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if (-not $cmd) { return $false }
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $cmd.Source @versionArgs 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false } finally { $ErrorActionPreference = $prev }
}
$incomplete = @()
if (-not (Test-ToolRuns "git" @("--version"))) {
    Write-Host "Git not found - installing via winget (the plugin marketplace clones via Git, and the QA hook needs Git Bash)..." -ForegroundColor Cyan
    $gitExit = Install-WithWinget "Git.Git" "Git" "user" "git"
    if (-not (Test-ToolRuns "git" @("--version"))) {
        Write-Host "WARNING: Git still does not run (winget exit $gitExit). Install Git for Windows manually before /plugin marketplace add, or that step will fail." -ForegroundColor Yellow
        $incomplete += "Git does not run: /plugin marketplace add and the QA hook (Git Bash) will fail until Git for Windows is installed."
    }
}
if ($env:VIRTUAL_ENV) {
    # An active venv wins over every other Python: pip without --user
    # must land in THAT venv, never in a system Python found on PATH.
    $venvPython = Join-Path $env:VIRTUAL_ENV "Scripts\python.exe"
    if (-not (Test-Path $venvPython) -or -not (Test-Python $venvPython @())) {
        throw "A virtualenv is active ($env:VIRTUAL_ENV) but $venvPython is missing or older than Python 3.11. Run 'deactivate' and rerun the installer for a permanent user install, or activate a Python 3.11+ venv."
    }
    $python = $venvPython
    Write-Host "Active venv detected: installing into $python (not persisted to the user PATH)." -ForegroundColor Yellow
} else {
    $python = Get-RealPython
}
$isVenv = [bool]$env:VIRTUAL_ENV
if (-not $python) {
    Write-Host "Missing Python 3.11+ - installing via winget..." -ForegroundColor Cyan
    $wingetExit = Install-WithWinget "Python.Python.3.12" "Python 3.12"
    $python = Get-RealPython
    if (-not $python) {
        throw "Python 3.11+ still does not resolve after winget (exit $wingetExit). Close and reopen PowerShell, then rerun the installer; if it persists, install Python 3.12 manually and rerun."
    }
    if ($wingetExit -ne 0) { Write-Host "Python already present (winget exit $wingetExit); continuing because a real Python 3.11+ resolves." }
}
if ($python -and -not $isVenv) {
    # Get-RealPython can return a venv python that is merely on PATH
    # (VIRTUAL_ENV unset): pip --user would then be refused inside the
    # venv. Detect it via sys.prefix != sys.base_prefix and treat it
    # exactly like an active venv (no --user, no persisted PATH).
    $venvProbe = (& $python -c "import sys; print('1' if sys.prefix != sys.base_prefix else '0')")
    if ($LASTEXITCODE -eq 0 -and "$venvProbe".Trim() -eq "1") {
        $isVenv = $true
        Write-Host "Detected a venv Python on PATH ($python) without VIRTUAL_ENV: installing into that venv (no --user, not persisted to the user PATH). Deactivate/remove it from PATH and rerun for a permanent user install." -ForegroundColor Yellow
    }
}
if (-not (Test-ToolRuns "ffmpeg" @("-version")) -or
    -not (Test-ToolRuns "ffprobe" @("-version"))) {
    Write-Host "Missing FFmpeg/FFprobe - installing via winget (once)..." -ForegroundColor Cyan
    $wingetExit = Install-WithWinget "Gyan.FFmpeg" "FFmpeg"
    $missing = @(@("ffmpeg", "ffprobe") | Where-Object { -not (Test-ToolRuns $_ @("-version")) })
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
$pipArgs = @("-m", "pip", "install", "--upgrade")
if (-not $isVenv) { $pipArgs += "--user" }
# Upgrade pip ONLY when it is absent or older than 23; a working modern
# pip is left alone. PS 5.1 turns redirected native stderr into a
# terminating NativeCommandError under Stop, so probe under Continue
# like Test-Python -- but failures are PROPAGATED, never swallowed.
function Get-PipMajor {
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $out = & $python -m pip --version 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        if ("$out" -match "^pip (\d+)\.\d+") { return [int]$Matches[1] }
        return $null
    } catch { return $null } finally { $ErrorActionPreference = $prev }
}
$pipMajor = Get-PipMajor
if ($null -eq $pipMajor) {
    $prevEAP = $ErrorActionPreference
    try { $ErrorActionPreference = "Continue"; & $python -m ensurepip --upgrade 2>$null | Out-Null; $ensureExit = $LASTEXITCODE }
    catch { $ensureExit = 1 } finally { $ErrorActionPreference = $prevEAP }
    if ($ensureExit -ne 0) {
        throw "pip is missing and ensurepip failed (exit $ensureExit) for $python. Repair that Python (or deactivate the venv) and rerun the installer."
    }
    $pipMajor = Get-PipMajor
    if ($null -eq $pipMajor) { throw "pip still does not run after ensurepip for $python; repair that Python and rerun the installer." }
}
if ($pipMajor -lt 23) {
    Write-Host "pip $pipMajor is older than 23 - upgrading it first..." -ForegroundColor Cyan
    & $python @pipArgs pip
    Assert-LastExit "pip upgrade"
}
# Pin to this plugin's version so CLI and plugin cannot skew; if the
# pin is not on PyPI yet, fall back to latest with a clear warning.
& $python @pipArgs "reelforge-claude-code[transcribe]==6.4.25"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Pinned 6.4.25 not installable yet; trying latest [transcribe]..." -ForegroundColor Yellow
    & $python @pipArgs "reelforge-claude-code[transcribe]"
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: reelforge-claude-code[transcribe] could not be installed on Python $pyVersion." -ForegroundColor Yellow
    Write-Host "Installing the core package instead: editing/rendering works, but transcription" -ForegroundColor Yellow
    Write-Host "(faster-whisper) will be UNAVAILABLE until the extra is installed on Python 3.11-3.12." -ForegroundColor Yellow
    $incomplete += "Transcription extra ([transcribe]/faster-whisper) not installed on Python $pyVersion; core package only."
    & $python @pipArgs "reelforge-claude-code==6.4.25"
    if ($LASTEXITCODE -ne 0) { & $python @pipArgs reelforge-claude-code }
    Assert-LastExit "pip install reelforge-claude-code (core fallback)"
}
# pip --user puts reelforge.exe in the user Scripts folder, which is often
# NOT on PATH: add it persistently (user scope) and to this session.
if ($isVenv) {
    # Installed into the venv (no --user): its Scripts dir is where
    # reelforge.exe is, and it must NOT be persisted to the user PATH
    # (a deleted venv would leave a phantom entry).
    $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts'))").Trim()
    Write-Host "Installed into the venv ($scripts); not persisting it to the user PATH." -ForegroundColor Yellow
} else {
    $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))").Trim()
    $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
    if (-not $userPath) { $userPath = "" }
    $norm = { param($e) $e.Trim().TrimEnd("\").ToLower() }
    # PREPEND (segment-exact comparison, never a substring/wildcard
    # match): an older reelforge.exe earlier on PATH must not shadow
    # the one just installed. Other entries keep their order; empty
    # entries (which mean "current directory") are dropped.
    $restUserPath = @($userPath -split ";" | Where-Object { $_ -and (& $norm $_) -ne (& $norm $scripts) })
    $newUserPath = if ($userPath.TrimEnd(";")) { (@($scripts) + $restUserPath) -join ";" } else { $scripts }
    if ($newUserPath -ne $userPath) {
        [System.Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
        Write-Host "Put $scripts first on your user PATH (persistent)." -ForegroundColor Cyan
    }
}
$normSeg = { param($e) $e.Trim().TrimEnd("\").ToLower() }
$restSessionPath = @($env:Path -split ";" | Where-Object { $_ -and (& $normSeg $_) -ne (& $normSeg $scripts) })
$env:Path = (@($scripts) + $restSessionPath) -join ";"
$resolvedCmd = Get-Command reelforge -ErrorAction SilentlyContinue
if (-not $resolvedCmd) {
    throw "reelforge was installed to $scripts but does not resolve on PATH. Open a new PowerShell and run: reelforge doctor"
}
$expectedExe = Join-Path $scripts "reelforge.exe"
if ((& $normSeg $resolvedCmd.Source) -ne (& $normSeg $expectedExe)) {
    throw "reelforge resolves to $($resolvedCmd.Source), not the just-installed $expectedExe - an older install is shadowing it on PATH. Remove/reorder that entry, open a new PowerShell, and rerun the installer."
}
$installedVersion = (& $expectedExe --version)
Assert-LastExit "reelforge --version"
$installedVersion = "$installedVersion".Trim()
if ($installedVersion -ne "6.4.25") {
    Write-Host "WARNING: reelforge --version reports $installedVersion, not the plugin pin 6.4.25 (CLI/plugin skew)." -ForegroundColor Yellow
    $incomplete += "CLI version $installedVersion != plugin pin 6.4.25; rerun the installer once 6.4.25 is on PyPI so CLI and plugin match."
} else {
    Write-Host "Verified: $expectedExe (reelforge --version = 6.4.25)." -ForegroundColor Green
}
# Capture the doctor exit instead of throwing on it: the plugin/MCP
# instructions below and the INCOMPLETE summary must still print.
$doctorExit = 0
try { & $expectedExe doctor; $doctorExit = $LASTEXITCODE } catch { $doctorExit = 1 }
if ($doctorExit -ne 0) {
    Write-Host "WARNING: reelforge doctor failed (exit $doctorExit); see its output above." -ForegroundColor Yellow
    $incomplete += "reelforge doctor failed (exit $doctorExit): fix the items it reported, then rerun 'reelforge doctor'."
}
Write-Host "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)." -ForegroundColor Yellow
Write-Host "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code" -ForegroundColor Yellow
Write-Host "then:                 /plugin install reelforge-claude-code@reelforge" -ForegroundColor Yellow
Write-Host "(Plugin commands are namespaced: /reelforge-claude-code:doctor, /reelforge-claude-code:onboard.)" -ForegroundColor Yellow
Write-Host "Codex Desktop (no plugin): in your own project, register the MCP server globally with:" -ForegroundColor Yellow
Write-Host "  codex mcp add reelforge -- `"$expectedExe`" mcp" -ForegroundColor Yellow
Write-Host "(Absolute path on purpose: the MCP server otherwise calls plain 'reelforge' from the app's PATH, which a GUI-launched app may not inherit from your shell.)" -ForegroundColor Yellow
Write-Host "and copy AGENTS.md from the repo clone into your project (or open the clone itself, where .codex/config.toml already registers it)." -ForegroundColor Yellow
Write-Host "IMPORTANT: if Claude Code Desktop / Codex Desktop is already open, close and REOPEN it now: an already-open app does not inherit the new user PATH, so plain 'reelforge' (plugin commands and the .mcp.json MCP server) will not resolve inside it until it is reopened." -ForegroundColor Yellow
Write-Host "Then open Claude Code Desktop or Codex Desktop in your project folder and choose mode 1, 2 or 3." -ForegroundColor Green
if ($incomplete.Count -gt 0) {
    Write-Host "`nINCOMPLETE INSTALL - the CLI works, but these items still need attention:" -ForegroundColor Yellow
    foreach ($item in $incomplete) { Write-Host "  - $item" -ForegroundColor Yellow }
    exit 2
}
