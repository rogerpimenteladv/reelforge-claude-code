# ReelForge for Claude Code - Windows installer (no admin required)
$ErrorActionPreference = "Stop"
Write-Host "ReelForge installer" -ForegroundColor Yellow

function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE). Fix the error above and rerun the installer." }
}
function Refresh-Path {
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [System.Environment]::GetEnvironmentVariable("Path", "User")
}
function Test-Python($exe, $prefixArgs) {
    # Validate by executing: a real Microsoft Store Python passes, the
    # Store stub (opens the Store, no interpreter) does not.
    & $exe @prefixArgs -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
    return ($LASTEXITCODE -eq 0)
}
function Get-RealPython {
    # Prefer the py launcher (works even when python is not on PATH),
    # then every python on PATH; require 3.11+ by execution.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        if (Test-Python "py" @("-3")) {
            $path = & py -3 -c "import sys; print(sys.executable)"
            if ($LASTEXITCODE -eq 0 -and $path) { return $path.Trim() }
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
    winget install -e --id $id --accept-source-agreements --accept-package-agreements
    # winget returns non-zero when the package is already installed /
    # no upgrade applies; that is success for our purposes.
    if ($LASTEXITCODE -ne 0) { Write-Host "$label already present or no upgrade (winget exit $LASTEXITCODE); continuing." }
    Refresh-Path
}

$python = Get-RealPython
if (-not $python) {
    Write-Host "Missing Python 3.11+ - installing via winget..." -ForegroundColor Cyan
    Install-WithWinget "Python.Python.3.12" "Python 3.12"
    $python = Get-RealPython
    if (-not $python) {
        throw "Python 3.11+ was installed but is not on PATH yet. Close and reopen PowerShell, then rerun the installer."
    }
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Write-Host "Missing FFmpeg/FFprobe - installing via winget (once)..." -ForegroundColor Cyan
    Install-WithWinget "Gyan.FFmpeg" "FFmpeg"
}
& $python -m pip install --user --upgrade "reelforge-claude-code[transcribe]"
Assert-LastExit "pip install reelforge-claude-code"
# pip --user puts reelforge.exe in the user Scripts folder, which is often
# NOT on PATH: add it persistently (user scope) and to this session.
$scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))").Trim()
$userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
if (-not $userPath) { $userPath = "" }
if (($userPath -split ";") -notcontains $scripts) {
    [System.Environment]::SetEnvironmentVariable("Path", ($userPath.TrimEnd(";") + ";" + $scripts), "User")
    Write-Host "Added $scripts to your user PATH (persistent)." -ForegroundColor Cyan
}
$env:Path += ";" + $scripts
if (-not (Get-Command reelforge -ErrorAction SilentlyContinue)) {
    throw "reelforge was installed to $scripts but does not resolve on PATH. Open a new PowerShell and run: reelforge doctor"
}
reelforge doctor
Assert-LastExit "reelforge doctor"
Write-Host "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)." -ForegroundColor Yellow
Write-Host "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code" -ForegroundColor Yellow
Write-Host "then:                 /plugin install reelforge-claude-code@reelforge" -ForegroundColor Yellow
Write-Host "(Plugin commands are namespaced: /reelforge-claude-code:doctor, /reelforge-claude-code:onboard. Codex Desktop uses AGENTS.md + MCP instead.)" -ForegroundColor Yellow
Write-Host "Then open Claude Code Desktop or Codex Desktop in your project folder and choose mode 1, 2 or 3." -ForegroundColor Green
