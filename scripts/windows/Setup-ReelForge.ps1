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

  Setup does NOT change your PATH: the CLI lives in this clone's
  .venv\Scripts, while the plugin commands call plain 'reelforge'.
  Add .venv\Scripts to your PATH or also run install.ps1 (pip --user
  + persistent PATH), then close and reopen Claude Code Desktop.

.EXAMPLE
  powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1
  powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File scripts\windows\Setup-ReelForge.ps1 -Install
#>
[CmdletBinding()]
param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"
# Resolve a symlinked invocation before deriving the root: a link
# or stray copy outside the clone would create .venv / pip-install
# editable into another tree (or die with a raw path error).
$scriptPath = $PSCommandPath
if ($scriptPath) {
    # Loop: a link -> link -> clone chain must resolve fully.
    for ($hop = 0; $hop -lt 40; $hop++) {
        $scriptItem = Get-Item -LiteralPath $scriptPath -Force
        if (-not ($scriptItem.LinkType -and $scriptItem.Target)) { break }
        $target = @($scriptItem.Target)[0]
        if (-not [System.IO.Path]::IsPathRooted($target)) {
            $target = Join-Path (Split-Path -Parent $scriptPath) $target
        }
        $scriptPath = $target
    }
    $finalItem = Get-Item -LiteralPath $scriptPath -Force -ErrorAction SilentlyContinue
    if ($finalItem -and $finalItem.LinkType -and $finalItem.Target) {
        throw "Setup-ReelForge: too many symlink hops (>40) resolving '$PSCommandPath' - symlink loop? Fix the link chain and rerun."
    }
    $scriptDir = Split-Path -Parent $scriptPath
} else {
    $scriptDir = $PSScriptRoot
}
$RepoRoot = Resolve-Path -LiteralPath (Join-Path $scriptDir "..\..")
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "pyproject.toml")) -or
    -not (Test-Path -LiteralPath (Join-Path $RepoRoot "install.ps1"))) {
    throw "Setup-ReelForge: pyproject.toml/install.ps1 not found under $RepoRoot - run it from a ReelForge clone (scripts\windows\Setup-ReelForge.ps1), not via a stray copy or broken symlink."
}

# Refuse to run inside the Claude Code plugin cache: an editable
# install + .venv there is wiped/replaced on plugin updates and the
# plugin commands call plain 'reelforge' from PATH, not this venv.
# The plugin-root install.ps1 is the supported path there.
$normalizedRoot = ($RepoRoot.Path -replace "/", "\").ToLowerInvariant()
if ($normalizedRoot -match "\\\.claude\\plugins\\cache(\\|$)") {
    throw "This copy of ReelForge is inside the Claude Code plugin cache ($($RepoRoot.Path)), so an editable .venv install here would be lost on plugin updates. Run the plugin-root installer instead: powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File '$($RepoRoot.Path -replace "'", "''")\install.ps1'"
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
function Test-CondaPython($exe) {
    # A Conda python has sys.prefix == sys.base_prefix yet lives in a
    # deletable environment: conda-meta under its prefix, or its
    # prefix is the active $env:CONDA_PREFIX. Probe under Continue
    # and decide only by exit code (PS 5.1 / Stop).
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $exe -c "import os,sys; raise SystemExit(0 if (os.path.isdir(os.path.join(sys.prefix,'conda-meta')) or (os.environ.get('CONDA_PREFIX') and os.path.normcase(os.path.abspath(sys.prefix)) == os.path.normcase(os.path.abspath(os.environ['CONDA_PREFIX'])))) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false } finally { $ErrorActionPreference = $prev }
}
function Get-VenvCondaBase($root) {
    # pyvenv.cfg home is the base interpreter's directory (the
    # Conda prefix itself), so conda-meta sits INSIDE home, not in
    # its parent. Returns the home when the .venv depends on a
    # Conda environment, else $null. CONDA_PREFIX match needs a
    # directory boundary (C:\conda must not match C:\conda2).
    $venvCfg = Join-Path $root ".venv\pyvenv.cfg"
    if (-not (Test-Path -LiteralPath $venvCfg)) { return $null }
    $homeLine = Get-Content -LiteralPath $venvCfg | Where-Object { $_ -match '^home\s*=\s*(.+)$' } | Select-Object -First 1
    if (-not $homeLine -or $homeLine -notmatch '^home\s*=\s*(.+)$') { return $null }
    $venvHome = $Matches[1].Trim()
    if (Test-Path -LiteralPath (Join-Path $venvHome "conda-meta")) { return $venvHome }
    if ($env:CONDA_PREFIX) {
        $prefix = $env:CONDA_PREFIX.TrimEnd("\").ToLower()
        $homeLower = $venvHome.TrimEnd("\").ToLower()
        if ($homeLower -eq $prefix -or $homeLower.StartsWith($prefix + "\")) { return $venvHome }
    }
    return $null
}
function Test-VenvPython($exe) {
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $exe -c "import sys; raise SystemExit(0 if sys.prefix != sys.base_prefix else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false } finally { $ErrorActionPreference = $prev }
}
function Test-StorePython($exe) {
    # A real Microsoft Store Python runs, but its user site is
    # redirected under LocalCache\local-packages: pip --user puts
    # reelforge.exe outside the nt_user Scripts dir this installer
    # persists on PATH, leaving a phantom PATH entry. Never treat
    # it as a permanent install; winget/python.org Python instead.
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $exe -c "import sys; p=(sys.executable+'|'+sys.base_prefix).lower().replace('/','\\'); raise SystemExit(0 if '\\microsoft\\windowsapps\\' in p else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
} catch {
        return $false
} finally {
        $ErrorActionPreference = $prev
}
}
function Get-HostArch {
    $arch = $null
    try {
        $arch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    } catch { }
    if (-not $arch) {
        $arch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    }
    switch ("$arch".ToLower()) {
        "x64" { return "amd64" }
        "amd64" { return "amd64" }
        "arm64" { return "arm64" }
        "x86" { return "x86" }
        default { return "$arch".ToLower() }
    }
}
function Get-PythonInfo($exe) {
    # Version + machine + bitness in one probe: an x86 Python on
    # ARM64 Windows (or 32-bit anywhere) runs via emulation, but
    # pip installs matching-arch wheels and native deps can
    # mismatch. ArchRank 0 = native 64-bit (or unknown), 1 = not.
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $out = & $exe -c "import platform,struct,sys; print('{0}.{1}|{2}|{3}'.format(sys.version_info.major,sys.version_info.minor,platform.machine(),struct.calcsize('P')*8))" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $parts = "$out".Trim() -split "\|"
        if ($parts.Count -lt 1 -or -not $parts[0]) { return $null }
        $machine = if ($parts.Count -gt 1) { $parts[1].Trim().ToLower() } else { "" }
        if ($machine -eq "x86_64") { $machine = "amd64" }
        if ($machine -eq "aarch64") { $machine = "arm64" }
        $bits = if ($parts.Count -gt 2) { $parts[2].Trim() } else { "" }
        $hostArch = Get-HostArch
        $archRank = 0
        if ($machine -and $hostArch -and
            ($machine -ne $hostArch -or ($bits -and $bits -ne "64"))) {
            $archRank = 1
        }
        return [pscustomobject]@{
            Version = $parts[0].Trim(); Machine = $machine
            Bits = $bits; ArchRank = $archRank; HostArch = $hostArch }
    } catch { return $null } finally { $ErrorActionPreference = $prev }
}
    function Get-RealPython {
    # Collect EVERY candidate (py launcher + every python on PATH)
    # before choosing: returning the launcher's 3.13/3.14 first used
    # to skip a permanent 3.12/3.11 that only exists on PATH, forcing
    # the core-only [transcribe] fallback. Preference: native-arch
    # first, then permanent 3.12, then 3.11 (the [transcribe]
    # wheel range), then the newest permanent; venv/Conda only
    # as a last resort, ranked the same way (never first-found).
    $permanent = @()
    $fallback = @()
    $seen = @{}
    $candidates = @()
    $pyCmd = Get-Command py -CommandType Application -ErrorAction SilentlyContinue
    if ($pyCmd) {
        foreach ($ver in @("-3.12", "-3.11", "-3")) {
            if (Test-PythonExe "py" @($ver)) {
                $path = & $pyCmd.Source $ver -c "import sys; print(sys.executable)"
                if ($LASTEXITCODE -eq 0 -and $path) { $candidates += "$path".Trim() }
            }
        }
    }
    foreach ($cmd in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        $candidates += $cmd.Source
    }
    foreach ($candidate in $candidates) {
        if (-not $candidate -or $seen.ContainsKey($candidate.ToLower())) { continue }
        $seen[$candidate.ToLower()] = $true
        if ($candidate -match '\\Microsoft\\WindowsApps\\') {
            Write-Host "Skipping Microsoft Store Python stub ($candidate) without executing it: install Python 3.12 via winget or python.org for a permanent install." -ForegroundColor Yellow
            continue
        }
        if (-not (Test-PythonExe $candidate @())) { continue }
        $info = Get-PythonInfo $candidate
        if (-not $info) { continue }
        $version = $info.Version
        if (Test-StorePython $candidate) {
            Write-Host "Skipping Microsoft Store Python ($candidate): its redirected user site would leave a phantom PATH entry. Install Python 3.12 via winget or python.org for a permanent install." -ForegroundColor Yellow
            continue
        }
        $rank = if ($version -eq "3.12") { 0 } elseif ($version -eq "3.11") { 1 } else { 2 }
        $entry = [pscustomobject]@{ Path = $candidate; Rank = $rank; Version = [version]$version; ArchRank = $info.ArchRank; Machine = $info.Machine; Bits = $info.Bits; HostArch = $info.HostArch }
        if ((Test-VenvPython $candidate) -or (Test-CondaPython $candidate)) {
            $fallback += $entry
            continue
        }
        $permanent += $entry
    }
    $pool = if ($permanent.Count -gt 0) { $permanent } else { $fallback }
    if ($pool.Count -eq 0) { return $null }
    $chosen = $pool | Sort-Object ArchRank, Rank, @{ Expression = "Version"; Descending = $true } | Select-Object -First 1
    if ($chosen.ArchRank -eq 1) {
        Write-Host "WARNING: the selected Python ($($chosen.Path), $($chosen.Machine)/$($chosen.Bits)-bit) does not match this machine's architecture ($($chosen.HostArch)): it runs via emulation, pip will install $($chosen.Machine) wheels, and native dependencies may mismatch. Prefer a native $($chosen.HostArch) Python 3.12/3.11 and rerun." -ForegroundColor Yellow
    }
    return $chosen.Path
}
function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE); see the output above." }
}
function Invoke-PipRedacted($pipArgs) {
    # Capture pip output and print it redacted (index URLs can carry
    # credentials); return the exit code for the caller to assert.
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $lines = @(& ".venv\Scripts\python.exe" @pipArgs 2>&1 | ForEach-Object { "$_" })
        $code = $LASTEXITCODE
    } catch { $lines = @("$($_.Exception.Message)"); $code = 1 }
    finally { $ErrorActionPreference = $prev }
    foreach ($line in $lines) { Write-Host ($line -replace "`t", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1' -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1') }
    return $code
}
function Remove-BrokenVenv {
    # PS 5.1 Remove-Item -Recurse -Force follows junctions/symlinks
    # and deletes the TARGET's contents. Never recurse through a
    # reparse point: remove only the link itself, and refuse if links
    # hide inside .venv. Caller must be in the repo root.
    $venvItem = Get-Item ".venv" -Force
    if ($venvItem.LinkType -or ($venvItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
        [System.IO.Directory]::Delete($venvItem.FullName, $false)
        if (Test-Path ".venv") {
            throw ".venv is a junction/symlink ($($venvItem.LinkType)) and could not be removed as a link only; remove the link manually (not its target) and rerun with -Install."
        }
    } else {
        $innerLinks = @(Get-ChildItem ".venv" -Recurse -Force -Attributes ReparsePoint -ErrorAction SilentlyContinue)
        if ($innerLinks.Count -gt 0) {
            throw ".venv contains junctions/symlinks (e.g. $($innerLinks[0].FullName)); refusing to delete recursively through them. Remove .venv manually and rerun with -Install."
        }
        Remove-Item -Recurse -Force ".venv"
    }
}
function Refresh-Path {
    $seen = @{}; $parts = @()
    foreach ($chunk in @($env:Path,
            [System.Environment]::GetEnvironmentVariable("Path", "Machine"),
            [System.Environment]::GetEnvironmentVariable("Path", "User"))) {
        foreach ($entry in ($chunk -split ";")) {
            $e = $entry.Trim().TrimEnd("\")
            # Drop relative entries (".", "tools\bin", "\bin",
            # bare "C:"): they resolve against the installer cwd,
            # so a planted python.exe/git.exe there would run
            # before validation (parity with install.sh).
            # %VAR% is expanded only for this check; the original
            # entry is kept. Fully qualified = drive-letter only:
                # a UNC entry would execute a network binary
                # (SMB/NTLM) in the probes below, so it is dropped
                # like a relative entry.
            $expanded = [System.Environment]::ExpandEnvironmentVariables($entry.Trim().Trim('"'))
            if ($e -and $expanded -match '^[A-Za-z]:[\\/]' -and -not $seen.ContainsKey($e.ToLower())) {
                $seen[$e.ToLower()] = $true; $parts += $entry.Trim()
            }
        }
    }
    $env:Path = $parts -join ";"
}
# Save/restore the session PATH around Refresh-Path: this script
# promises NOT to change PATH, so the Machine+User merge (and the
# relative/empty-entry drop) must not leak into a session that
# dot-sources or `&`-invokes it, on exit and throw alike (the
# try/finally around the main body below calls the restore).
$script:ReelForgePrevPathSet = $null
$script:ReelForgePrevPath = $null
function Restore-OriginalPath {
    if ($null -eq $script:ReelForgePrevPathSet) { return }
    if ($script:ReelForgePrevPathSet) {
        $env:Path = $script:ReelForgePrevPath
    } else {
        Remove-Item Env:Path -ErrorAction SilentlyContinue
    }
}
function Install-WithWinget($id, $label, $scope, $verifyCommand) {
    # Same contract as install.ps1: winget also returns non-zero when
    # the package is already installed / no upgrade applies, so the
    # caller tolerates a non-zero exit only after verifying the
    # binary actually resolves on the refreshed PATH.
    # Out-Host: keep winget's stdout out of this function's return value.
    $wingetArgs = @("install", "--id", $id, "--exact", "--source", "winget",
        "--accept-source-agreements", "--accept-package-agreements")
    if ($scope) { $wingetArgs += @("--scope", $scope) }
    $wingetCmd = Get-Command winget -CommandType Application -ErrorAction SilentlyContinue
    if (-not $wingetCmd) { throw "winget not found (no winget.exe application); install 'App Installer' from the Microsoft Store, then rerun." }
    & $wingetCmd.Source @wingetArgs | Out-Host
    $exitCode = $LASTEXITCODE
    Refresh-Path
    # Retry decision by EXECUTION, not existence: a broken shim/stub
    # passes Get-Command but does not run. It triggers the no-scope
    # retry only when NO working copy exists behind it (see the
    # shadowed case below). Python is verified as a real 3.11+
    # interpreter. $verifyCommand may name SEVERAL binaries (ffmpeg
    # AND ffprobe): verifying ffmpeg alone let a missing ffprobe
    # skip the retry and fail later with no second chance.
    $verifyRuns = $false
    # A working binary shadowed by a broken shim is NOT fixed by a
    # no-scope (possibly admin) reinstall: the broken first PATH entry
    # still wins. Test-ToolRuns publishes $toolDiagnosis in this
    # scope ("ok" / "shadowed" / "missing"); the retry below fires
    # only when some named binary has NO working copy on PATH.
    $retryUseful = $false
    $shadowedTools = @()
    if ($verifyCommand -eq "python") {
        # Get-RealPython already scans py + every python on PATH, so a
        # working interpreter behind a broken shim counts as provided.
        $verifyRuns = [bool](Get-RealPython)
        if ($verifyRuns -eq $false) { $retryUseful = $true }
    } elseif ($verifyCommand) {
        $verifyRuns = $true
        foreach ($verifyCommand in @($verifyCommand)) {
            $verifyArgs = if ($verifyCommand -in @("ffmpeg", "ffprobe")) { @("-version") } else { @("--version") }
            $toolDiagnosis = "missing"
            if (-not (Test-ToolRuns $verifyCommand $verifyArgs)) { $verifyRuns = $false }
            if ($toolDiagnosis -eq "shadowed") { $shadowedTools += $verifyCommand }
            elseif ($toolDiagnosis -ne "ok") { $retryUseful = $true }
        }
    }
    if ($scope -and $exitCode -ne 0 -and $verifyCommand -and -not $verifyRuns -and $retryUseful) {
        Write-Host "winget --scope $scope did not provide $label (exit $exitCode); retrying without a scope (this retry may prompt for administrator approval)..." -ForegroundColor Yellow
        & $wingetCmd.Source install --id $id --exact --source winget --accept-source-agreements --accept-package-agreements | Out-Host
        $exitCode = $LASTEXITCODE
        Refresh-Path
    } elseif ($scope -and $exitCode -ne 0 -and $verifyCommand -and -not $verifyRuns -and $shadowedTools.Count -gt 0) {
        Write-Host "Not retrying winget without a scope for $label`: a working $($shadowedTools -join ', ') already exists on PATH, shadowed by a broken shim earlier on PATH (see the warning above). Remove/reorder the broken PATH entry - reinstalling, even as administrator, will not fix the shadow." -ForegroundColor Yellow
    }
    return $exitCode
}
function Get-ExeMachine($path) {
    # PE header machine type (0x8664 amd64, 0xAA64 arm64, 0x14c x86).
    try {
        # Header only: never read a whole (possibly planted) binary.
        $fs = [System.IO.File]::OpenRead($path)
        try {
            $head = New-Object byte[] 512
            if ($fs.Read($head, 0, 512) -lt 512 -or $head[0] -ne 0x4D -or $head[1] -ne 0x5A) { return $null }
            $pe = [System.BitConverter]::ToInt32($head, 0x3C)
            if ($pe -lt 0 -or $pe + 6 -gt 1048576) { return $null }
            $bytes = New-Object byte[] 6
            [void]$fs.Seek($pe, [System.IO.SeekOrigin]::Begin)
            if ($fs.Read($bytes, 0, 6) -lt 6) { return $null }
            $pe = 0
        } finally { $fs.Dispose() }
        switch ([System.BitConverter]::ToUInt16($bytes, $pe + 4)) {
            0x8664 { return "amd64" }
            0xAA64 { return "arm64" }
            0x14C { return "x86" }
            default { return $null }
        }
    } catch { return $null }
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

# PIP_REQUIRE_VIRTUALENV / PIP_USER / PYTHONNOUSERSITE / PYTHONHOME /
# PYTHONPATH inherited from
# the user's environment silently break this install (pip refuses a
# non-venv install, forces --user inside a venv, or disables the user
# site pip is installing into) with no hint why. Save and clear them
# for the installer's own pip invocations only, then
# restore them exactly (unset stays unset) (throw paths included, via the finally below).
function Clear-InstallerPipEnv {
    # Also PYTHONUSERBASE (moves the user site) and the pip
    # constraint/binary variables that can break or redirect the
    # install. PYTHONSAFEPATH is SET to 1 (env form of
    # `python -P`, so a module in the cwd cannot hijack
    # probes/pip/reelforge) and restored afterwards.
    $saved = @{}
    foreach ($name in @("PIP_NO_DEPS", "PIP_REQUIRE_VIRTUALENV", "PIP_USER", "PIP_TARGET", "PIP_PREFIX", "PIP_ROOT", "PIP_CONSTRAINT", "PIP_BUILD_CONSTRAINT", "PIP_REQUIRE_HASHES", "PIP_ONLY_BINARY", "PIP_NO_BINARY", "PIP_PREFER_BINARY", "PIP_NO_BUILD_ISOLATION", "PIP_EXISTS_ACTION", "PIP_NO_COMPILE", "PIP_NO_INDEX", "PIP_LOG", "PIP_REQUIREMENT", "PIP_EDITABLE", "PIP_CONFIG_SETTINGS", "PIP_SRC", "PIP_REPORT", "PIP_DRY_RUN", "PIP_PRE", "PIP_PYTHON", "PIP_PLATFORM", "PIP_ABI", "PIP_IMPLEMENTATION", "PIP_PYTHON_VERSION", "PIP_IGNORE_REQUIRES_PYTHON", "PIP_FORCE_REINSTALL", "PIP_IGNORE_INSTALLED", "PIP_UPGRADE", "PIP_UPGRADE_STRATEGY", "PIP_BREAK_SYSTEM_PACKAGES", "PIP_GLOBAL_OPTION", "PIP_INSTALL_OPTION", "PIP_KEYRING_PROVIDER", "PIP_VERBOSE", "PIP_QUIET", "PIP_TIMEOUT", "PIP_RETRIES", "PIP_NO_CACHE_DIR", "PIP_ROOT_USER_ACTION", "PIP_USE_FEATURE", "PIP_USE_DEPRECATED", "PIP_CHECK_BUILD_DEPENDENCIES", "PIP_HASH", "PIP_NO_INPUT", "PIP_ISOLATED", "PIP_NO_CLEAN", "PIP_COMPILE", "PIP_NO_WARN_CONFLICTS", "PIP_NO_WARN_SCRIPT_LOCATION", "PIP_PROGRESS_BAR", "PIP_DEBUG", "PIP_USE_PEP517", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_NO_COLOR", "PIP_NO_PYTHON_VERSION_WARNING", "FFREPORT", "OPENSSL_CONF", "OPENSSL_MODULES", "SSLKEYLOGFILE", "PYTHON_KEYRING_BACKEND", "GIT_TRACE", "GIT_TRACE_PACKET", "GIT_TRACE_CURL", "PYTHONNOUSERSITE", "PYTHONHOME", "PYTHONPATH", "PYTHONUSERBASE", "PYTHONSAFEPATH", "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE", "PYTHONDEBUG", "PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC", "PYTHONWARNINGS", "PY_PYTHON", "PY_PYTHON3", "PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT", "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONCOERCECLOCALE", "CC", "CFLAGS", "LDFLAGS", "ARCHFLAGS", "CL", "LINK", "INCLUDE", "LIB", "TMPDIR", "TEMP", "TMP", "CXX", "CPPFLAGS", "AR", "LD", "RANLIB", "STRIP", "RUSTC", "RUSTC_WRAPPER", "RUSTFLAGS", "SDKROOT", "DEVELOPER_DIR", "MACOSX_DEPLOYMENT_TARGET", "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF", "GIT_TRACE2_CONFIG_PARAMS", "GIT_PAGER", "PAGER", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CONFIG_NOSYSTEM", "GIT_SSL_NO_VERIFY", "GIT_ALLOW_PROTOCOL", "GIT_EXEC_PATH", "GIT_SSH_COMMAND", "GIT_SSH", "GIT_ASKPASS", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_PARAMETERS", "GIT_PROXY_COMMAND", "GIT_DIR", "GIT_WORK_TREE", "GIT_TEMPLATE_DIR", "GIT_SSL_CAINFO")) {
        if (Test-Path "Env:$name") {
            $saved[$name] = (Get-Item "Env:$name").Value
            Remove-Item "Env:$name"
        } else {
            $saved[$name] = $null
        }
    }
    Set-Item "Env:PYTHONSAFEPATH" "1"
    return $saved
}
function Restore-InstallerPipEnv($saved) {
    if (-not $saved) { return }
    foreach ($name in @("PIP_NO_DEPS", "PIP_REQUIRE_VIRTUALENV", "PIP_USER", "PIP_TARGET", "PIP_PREFIX", "PIP_ROOT", "PIP_CONSTRAINT", "PIP_BUILD_CONSTRAINT", "PIP_REQUIRE_HASHES", "PIP_ONLY_BINARY", "PIP_NO_BINARY", "PIP_PREFER_BINARY", "PIP_NO_BUILD_ISOLATION", "PIP_EXISTS_ACTION", "PIP_NO_COMPILE", "PIP_NO_INDEX", "PIP_LOG", "PIP_REQUIREMENT", "PIP_EDITABLE", "PIP_CONFIG_SETTINGS", "PIP_SRC", "PIP_REPORT", "PIP_DRY_RUN", "PIP_PRE", "PIP_PYTHON", "PIP_PLATFORM", "PIP_ABI", "PIP_IMPLEMENTATION", "PIP_PYTHON_VERSION", "PIP_IGNORE_REQUIRES_PYTHON", "PIP_FORCE_REINSTALL", "PIP_IGNORE_INSTALLED", "PIP_UPGRADE", "PIP_UPGRADE_STRATEGY", "PIP_BREAK_SYSTEM_PACKAGES", "PIP_GLOBAL_OPTION", "PIP_INSTALL_OPTION", "PIP_KEYRING_PROVIDER", "PIP_VERBOSE", "PIP_QUIET", "PIP_TIMEOUT", "PIP_RETRIES", "PIP_NO_CACHE_DIR", "PIP_ROOT_USER_ACTION", "PIP_USE_FEATURE", "PIP_USE_DEPRECATED", "PIP_CHECK_BUILD_DEPENDENCIES", "PIP_HASH", "PIP_NO_INPUT", "PIP_ISOLATED", "PIP_NO_CLEAN", "PIP_COMPILE", "PIP_NO_WARN_CONFLICTS", "PIP_NO_WARN_SCRIPT_LOCATION", "PIP_PROGRESS_BAR", "PIP_DEBUG", "PIP_USE_PEP517", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_NO_COLOR", "PIP_NO_PYTHON_VERSION_WARNING", "FFREPORT", "OPENSSL_CONF", "OPENSSL_MODULES", "SSLKEYLOGFILE", "PYTHON_KEYRING_BACKEND", "GIT_TRACE", "GIT_TRACE_PACKET", "GIT_TRACE_CURL", "PYTHONNOUSERSITE", "PYTHONHOME", "PYTHONPATH", "PYTHONUSERBASE", "PYTHONSAFEPATH", "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE", "PYTHONDEBUG", "PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC", "PYTHONWARNINGS", "PY_PYTHON", "PY_PYTHON3", "PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT", "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONCOERCECLOCALE", "CC", "CFLAGS", "LDFLAGS", "ARCHFLAGS", "CL", "LINK", "INCLUDE", "LIB", "TMPDIR", "TEMP", "TMP", "CXX", "CPPFLAGS", "AR", "LD", "RANLIB", "STRIP", "RUSTC", "RUSTC_WRAPPER", "RUSTFLAGS", "SDKROOT", "DEVELOPER_DIR", "MACOSX_DEPLOYMENT_TARGET", "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF", "GIT_TRACE2_CONFIG_PARAMS", "GIT_PAGER", "PAGER", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CONFIG_NOSYSTEM", "GIT_SSL_NO_VERIFY", "GIT_ALLOW_PROTOCOL", "GIT_EXEC_PATH", "GIT_SSH_COMMAND", "GIT_SSH", "GIT_ASKPASS", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_PARAMETERS", "GIT_PROXY_COMMAND", "GIT_DIR", "GIT_WORK_TREE", "GIT_TEMPLATE_DIR", "GIT_SSL_CAINFO")) {
        if ($null -eq $saved[$name]) {
            Remove-Item "Env:$name" -ErrorAction SilentlyContinue
        } else {
            Set-Item "Env:$name" $saved[$name]
        }
    }
}
function Test-ToolRuns($name, $versionArgs) {
    # Existence is not enough: a broken shim/stub on PATH passes
    # Get-Command but fails when run. Validate by executing --version.
    # The FIRST match on PATH is what plain "$name" runs, so a broken
    # first shim shadows a working later install: name both paths.
    # Diagnosis for the caller (Install-WithWinget's retry decision):
    # $toolDiagnosis in the CALLER's scope is "ok" (first match
    # runs), "shadowed" (a later match runs, the first is broken)
    # or "missing" (no match runs). Caller-scope, not global, so
    # nothing leaks into the user's session under `irm ... | iex`.
    try { Set-Variable -Name toolDiagnosis -Value "missing" -Scope 1 -ErrorAction Stop } catch { }
    $cmds = @(Get-Command $name -All -ErrorAction SilentlyContinue)
    if ($cmds.Count -eq 0) { return $false }
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        foreach ($cmd in $cmds) {
            $ok = $false
            try { & $cmd.Source @versionArgs 2>$null | Out-Null; $ok = ($LASTEXITCODE -eq 0) } catch { $ok = $false }
            if ($cmd -eq $cmds[0] -and $ok) {
                try { Set-Variable -Name toolDiagnosis -Value "ok" -Scope 1 -ErrorAction Stop } catch { }
                return $true
            }
            if ($cmd -ne $cmds[0] -and $ok) {
                try { Set-Variable -Name toolDiagnosis -Value "shadowed" -Scope 1 -ErrorAction Stop } catch { }
                Write-Host "WARNING: broken $name shim at $($cmds[0].Source) shadows the working $name at $($cmd.Source). Remove/reorder the broken PATH entry - reinstalling will not fix the shadow." -ForegroundColor Yellow
                return $false
            }
        }
        return $false
    } finally { $ErrorActionPreference = $prev }
}
function Get-PersistedToolResolution($name) {
    # Simulate a NEW process's PATH: Machine entries first, then
    # User entries (that is the order Windows builds), expanding
    # %VAR% and honoring PATHEXT (plus .PS1, which PowerShell
    # resolves regardless). Returns the first candidate file a
    # new terminal/app would actually run, or $null. Mere
    # presence of the session tool's directory somewhere in the
    # persisted PATH is not enough: an earlier persisted entry
    # with a broken/stale copy shadows it in every new process.
    $pathextRaw = [System.Environment]::GetEnvironmentVariable("PATHEXT", "Machine")
        if (-not $pathextRaw) { $pathextRaw = [System.Environment]::GetEnvironmentVariable("PATHEXT", "User") }
        $exts = @($pathextRaw -split ";" | Where-Object { $_ })
    if ($exts.Count -eq 0) { $exts = @(".EXE", ".CMD", ".BAT") }
    if ($exts -notcontains ".PS1") { $exts += ".PS1" }
    foreach ($chunk in @([System.Environment]::GetEnvironmentVariable("Path", "Machine"),
            [System.Environment]::GetEnvironmentVariable("Path", "User"))) {
        foreach ($entry in ($chunk -split ";")) {
            $e = [System.Environment]::ExpandEnvironmentVariables($entry.Trim().Trim('"')).Trim()
            if (-not $e) { continue }
            # A relative persisted entry would resolve against
            # THIS installer cwd, not a new process cwd: skip it
            # instead of reporting a false persisted/shadow hit.
            if ($e -notmatch '^[A-Za-z]:[\\/]') { continue }
            foreach ($ext in $exts) {
                $candidate = Join-Path $e ($name + $ext.ToLower())
                if (Test-Path -LiteralPath $candidate) { return $candidate }
            }
        }
    }
    return $null
}
function Test-PersistedToolDir($name) {
    # True only when the simulated persisted resolution (Machine
    # then User, in order) is the same file this session runs:
    # a tool that only resolves via a session PATH entry (VS
    # Code terminal, manual $env:Path prepend) vanishes in new
    # terminals/apps, and one shadowed by an earlier persisted
    # entry is not the copy new processes will run.
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if (-not $cmd) { return $false }
    $persisted = Get-PersistedToolResolution $name
    if (-not $persisted) { return $false }
    $normFile = { param($p) $p.Trim().TrimEnd("\").ToLower() }
    return ((& $normFile $persisted) -eq (& $normFile $cmd.Source))
}
function Get-VenvInnerReparse($root) {
    # Junctions/symlinks INSIDE a reused .venv (site-packages,
    # Scripts) make pip write into the link target, outside the
    # clone, and make the .venv not self-contained. Scan the
    # whole tree; return the reparse items found (maybe none).
    $venvDir = Join-Path $root ".venv"
    if (-not (Test-Path -LiteralPath $venvDir)) { return @() }
    return @(Get-ChildItem -LiteralPath $venvDir -Recurse -Force -Attributes ReparsePoint -ErrorAction SilentlyContinue)
}
function Test-PlainReelforge($expectedVersion) {
    # Plugin commands call plain 'reelforge': existence on PATH is
    # not enough -- a broken shim or a stale install from another
    # version must not read as green. Execute 'reelforge --version'
    # (Continue + try/catch, exit code decides) and compare with
    # this clone's version. Returns Ok/Status/Version/Source.
    $cmd = Get-Command reelforge -ErrorAction SilentlyContinue
    if (-not $cmd) {
        return [pscustomobject]@{ Ok = $false; Status = "missing"; Version = $null; Source = $null }
    }
    $prev = $ErrorActionPreference
    $out = $null; $code = 1
    try {
        $ErrorActionPreference = "Continue"
        $out = & $cmd.Source --version 2>$null
        $code = $LASTEXITCODE
    } catch { $code = 1 } finally { $ErrorActionPreference = $prev }
    $version = if ($out) { "$out".Trim() } else { $null }
    if ($code -ne 0 -or -not $version) {
        return [pscustomobject]@{ Ok = $false; Status = "broken"; Version = $version; Source = $cmd.Source }
    }
    if ($expectedVersion -and $version -ne $expectedVersion) {
        return [pscustomobject]@{ Ok = $false; Status = "stale"; Version = $version; Source = $cmd.Source }
    }
    return [pscustomobject]@{ Ok = $true; Status = "ok"; Version = $version; Source = $cmd.Source }
}
function Test-Tool {
    param([string]$Name)
    if ($Name -eq "python") {
        $real = Get-RealPython
        if ($real) {
            $ver = Get-PythonVersion $real
            Write-Host "[ok]      python $ver -> $real" -ForegroundColor Green
            if (Test-CondaPython $real) {
                Write-Host "          WARNING: that Python is a Conda Python (conda-meta / CONDA_PREFIX); a .venv" -ForegroundColor Yellow
                Write-Host "          created from it depends on that Conda environment. Prefer a non-Conda Python 3.12/3.11." -ForegroundColor Yellow
            }
            if ($ver -and [version]$ver -gt [version]"3.12") {
                Write-Host "          WARNING: Python $ver is newer than 3.12; the .venv will use it and the" -ForegroundColor Yellow
                Write-Host "          [transcribe] extra (faster-whisper wheels) may not install. Prefer 3.12/3.11." -ForegroundColor Yellow
            }
            return $true
        }
        Write-Host "[missing] python (only the Microsoft Store stub, or older than 3.11)" -ForegroundColor Yellow
        return $false
    }
    $versionArgs = if ($Name -in @("ffmpeg", "ffprobe")) { @("-version") } else { @("--version") }
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd -and (Test-ToolRuns $Name $versionArgs)) {
        Write-Host "[ok]      $Name -> $($cmd.Source)" -ForegroundColor Green
        return $true
    }
    if ($cmd) {
        Write-Host "[broken]  $Name -> $($cmd.Source) (exists but '$Name $($versionArgs -join ' ')' fails)" -ForegroundColor Yellow
    } else {
        Write-Host "[missing] $Name" -ForegroundColor Yellow
    }
    return $false
}

function Show-CustomPipIndexWarning {
    # A custom pip index/config silently redirects where packages come
    # from (a private mirror, or a stale/dead one): warn with the
    # effective value -- credentials in the URL redacted -- but do not
    # block: a deliberate corporate mirror is legitimate.
    foreach ($name in @("PIP_NO_DEPS", "PIP_REQUIRE_VIRTUALENV", "PIP_USER", "PIP_TARGET", "PIP_PREFIX", "PIP_ROOT", "PYTHONNOUSERSITE", "PYTHONHOME", "PYTHONPATH", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_CONFIG_FILE", "PIP_FIND_LINKS", "PIP_TRUSTED_HOST", "PIP_PROXY", "PIP_CERT", "PIP_CLIENT_CERT", "PIP_CONSTRAINT", "PIP_BUILD_CONSTRAINT", "PIP_REQUIRE_HASHES", "PIP_ONLY_BINARY", "PIP_NO_BINARY", "PIP_PREFER_BINARY", "PIP_NO_BUILD_ISOLATION", "PIP_EXISTS_ACTION", "PIP_NO_COMPILE", "PIP_NO_INDEX", "PIP_LOG", "PIP_REQUIREMENT", "PIP_EDITABLE", "PIP_CONFIG_SETTINGS", "PIP_SRC", "PIP_REPORT", "PIP_DRY_RUN", "PIP_PRE", "PIP_PYTHON", "PIP_PLATFORM", "PIP_ABI", "PIP_IMPLEMENTATION", "PIP_PYTHON_VERSION", "PIP_IGNORE_REQUIRES_PYTHON", "PIP_FORCE_REINSTALL", "PIP_IGNORE_INSTALLED", "PIP_UPGRADE", "PIP_UPGRADE_STRATEGY", "PIP_BREAK_SYSTEM_PACKAGES", "PIP_GLOBAL_OPTION", "PIP_INSTALL_OPTION", "PIP_KEYRING_PROVIDER", "PIP_VERBOSE", "PIP_QUIET", "PIP_TIMEOUT", "PIP_RETRIES", "PIP_NO_CACHE_DIR", "PIP_ROOT_USER_ACTION", "PIP_USE_FEATURE", "PIP_USE_DEPRECATED", "PIP_CHECK_BUILD_DEPENDENCIES", "PIP_HASH", "PIP_NO_INPUT", "PIP_ISOLATED", "PIP_NO_CLEAN", "PIP_COMPILE", "PIP_NO_WARN_CONFLICTS", "PIP_NO_WARN_SCRIPT_LOCATION", "PIP_PROGRESS_BAR", "PIP_DEBUG", "PIP_USE_PEP517", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_NO_COLOR", "PIP_NO_PYTHON_VERSION_WARNING", "FFREPORT", "OPENSSL_CONF", "OPENSSL_MODULES", "SSLKEYLOGFILE", "PYTHON_KEYRING_BACKEND", "GIT_TRACE", "GIT_TRACE_PACKET", "GIT_TRACE_CURL", "PYTHONUSERBASE", "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE", "PYTHONDEBUG", "PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC", "PYTHONWARNINGS", "PY_PYTHON", "PY_PYTHON3", "PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT", "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONCOERCECLOCALE", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "PIP_CACHE_DIR", "CC", "CFLAGS", "LDFLAGS", "ARCHFLAGS", "CL", "LINK", "INCLUDE", "LIB", "TMPDIR", "TEMP", "TMP", "CXX", "CPPFLAGS", "AR", "LD", "RANLIB", "STRIP", "RUSTC", "RUSTC_WRAPPER", "RUSTFLAGS", "SDKROOT", "DEVELOPER_DIR", "MACOSX_DEPLOYMENT_TARGET", "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF", "GIT_TRACE2_CONFIG_PARAMS", "GIT_PAGER", "PAGER", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CONFIG_NOSYSTEM", "GIT_SSL_NO_VERIFY", "GIT_ALLOW_PROTOCOL", "GIT_EXEC_PATH", "GIT_SSH_COMMAND", "GIT_SSH", "GIT_ASKPASS", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_PARAMETERS", "GIT_PROXY_COMMAND", "GIT_DIR", "GIT_WORK_TREE", "GIT_TEMPLATE_DIR", "GIT_SSL_CAINFO")) {
        if (Test-Path "Env:$name") {
            $value = (Get-Item "Env:$name").Value
            if ($value) {
                $shown = ($value -replace "`t", ' ' -replace "[`r`n]", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1' -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1')
                if ($shown.Length -gt 500) { $shown = $shown.Substring(0, 500) + "..." }
                    Write-Host "WARNING: $name is set in your environment: $shown" -ForegroundColor Yellow
                if ($name -in @("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_CONFIG_FILE", "PIP_FIND_LINKS", "PIP_TRUSTED_HOST", "PIP_PROXY", "PIP_CERT", "PIP_CLIENT_CERT", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "PIP_CACHE_DIR")) {
                    Write-Host "pip will use that index/config/proxy instead of plain PyPI for this install; if the install fails or installs an unexpected build, unset it and rerun." -ForegroundColor Yellow
                } else {
                    Write-Host "It is cleared for this install only (your session value is restored afterwards); if you need it, adjust any manual pip command yourself." -ForegroundColor Yellow
                }
            }
        }
    }
}
function Show-PipConfigFileWarning($pythonExe) {
    # A pip config FILE (pip.ini) can set index-url/no-deps/find-links
    # with no env var at all: surface what pip itself reports. ONLY ever
    # called with this clone's .venv interpreter (after the venv exists
    # and ensurepip ran, or in check mode when that exe already exists):
    # probing a raw "python"/"py" opened the Microsoft Store stub, never
    # tried py when the stub existed, and read the wrong (non-venv)
    # config. The env-var warning above stays early; this probe waits.
    if (-not $pythonExe -or -not (Test-Path -LiteralPath $pythonExe)) { return }
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $cfg = @(& $pythonExe -m pip config list 2>$null | ForEach-Object { "$_" })
        if ($LASTEXITCODE -eq 0 -and $cfg.Count -gt 0) {
            Write-Host "WARNING: pip config file settings are in effect for ${pythonExe}:" -ForegroundColor Yellow
            foreach ($line in $cfg) { Write-Host ("  " + (($line -replace "`t", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1') -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1')) -ForegroundColor Yellow }
            Write-Host "If the install fails or installs an unexpected build, check that pip config (pip config list) and rerun." -ForegroundColor Yellow
        }
    } catch { } finally { $ErrorActionPreference = $prev }
}
# Clear before the first Python probe (PYTHONHOME/PYTHONPATH break
# the probes and `python -m venv`, not just pip); restored before the
# check-mode exits below and in the install finally.
# Warn BEFORE clearing, or the cleared variables could never be
# reported; the warning only reads the environment.
try {
Show-CustomPipIndexWarning
$savedPipEnv = Clear-InstallerPipEnv
# Sanitize/merge PATH BEFORE the first tool probe (check mode
# Test-Tool included): a relative inherited entry would resolve a
# planted python.exe/git.exe/ffmpeg.exe from the cwd.
$script:ReelForgePrevPathSet = Test-Path Env:Path
$script:ReelForgePrevPath = $env:Path
Refresh-Path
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
    # Check mode: probe the pip config FILE only via the existing .venv
    # interpreter, and only if it exists -- never a raw python/py.
    $venvPythonCheck = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPythonCheck) { Show-PipConfigFileWarning $venvPythonCheck }
}

# Check mode must not be false-green on prerequisites alone: ReelForge
# itself has to be installed in this clone's .venv and runnable.
$venvReelforge = Join-Path $RepoRoot ".venv\Scripts\reelforge.exe"
$hasReelforge = $false
if (Test-Path -LiteralPath $venvReelforge) {
    $prevEAP = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $rfVersion = & $venvReelforge --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $rfVersion) {
            $hasReelforge = $true
            Write-Host "[ok]      reelforge $("$rfVersion".Trim()) -> $venvReelforge" -ForegroundColor Green
        }
    } catch { } finally { $ErrorActionPreference = $prevEAP }
}
if (-not $hasReelforge) {
    Write-Host "[missing] reelforge in .venv ($venvReelforge not present or not runnable)" -ForegroundColor Yellow
}
if (-not $Install) {
    # Not false-green: the .venv CLI must match this clone's version and
    # pass doctor (encoders/filters), not merely exist and run --version.
    $versionOk = $false; $doctorOk = $false; $transcribeOk = $false
    $pyproject = Join-Path $RepoRoot "pyproject.toml"
    $cloneVersion = $null
    if (Test-Path -LiteralPath $pyproject) {
        $m = Select-String -LiteralPath $pyproject -Pattern '^version\s*=\s*"([^"]+)"' | Select-Object -First 1
        if ($m) { $cloneVersion = $m.Matches[0].Groups[1].Value }
    }
    if ($hasReelforge) {
        $versionOk = ($cloneVersion -and "$rfVersion".Trim() -eq $cloneVersion)
        if (-not $versionOk) {
            Write-Host "[stale]   reelforge $("$rfVersion".Trim()) in .venv != clone version $cloneVersion; run again with -Install." -ForegroundColor Yellow
        }
        $prevEAP = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            & $venvReelforge doctor
            $doctorOk = ($LASTEXITCODE -eq 0)
        } catch { } finally { $ErrorActionPreference = $prevEAP }
        if (-not $doctorOk) {
            Write-Host "[broken]  reelforge doctor failed; see its output above." -ForegroundColor Yellow
        }
        # Core-only installs (the -Install fallback) must not read as
        # complete here: transcription needs faster_whisper importable
        # in the .venv, which doctor does not require.
        $venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
        if (Test-Path -LiteralPath $venvPython) {
            $prevEAP = $ErrorActionPreference
            try {
                $ErrorActionPreference = "Continue"
                & $venvPython -c "import faster_whisper" 2>$null
                $transcribeOk = ($LASTEXITCODE -eq 0)
            } catch { } finally { $ErrorActionPreference = $prevEAP }
        }
        if (-not $transcribeOk) {
            Write-Host "[missing] [transcribe] extra (faster_whisper not importable in .venv); transcription unavailable." -ForegroundColor Yellow
        }
    }
    # Plugin commands call plain 'reelforge': a green check while it
    # does not resolve on PATH is a false green.
    $condaBase = Get-VenvCondaBase $RepoRoot
    $condaOk = -not $condaBase
    if (-not $condaOk) {
        Write-Host "[conda]   .venv was created from a Conda Python ($condaBase) and breaks if that environment is deleted; delete .venv and rerun with -Install outside Conda, using a non-Conda Python 3.12/3.11." -ForegroundColor Yellow
    }
    $innerReparse = @(Get-VenvInnerReparse $RepoRoot)
    $reparseOk = ($innerReparse.Count -eq 0)
    if (-not $reparseOk) {
        Write-Host "[link]    .venv contains junctions/symlinks inside it (e.g. $($innerReparse[0].FullName)); pip would write into the link target, outside the clone. Remove .venv manually (not the link targets) and rerun with -Install." -ForegroundColor Yellow
    }
    # Arch is part of green: an emulated .venv Python or ffmpeg
    # used to pass check mode while -Install called it INCOMPLETE.
    $archOk = $true
    $venvPythonArch = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPythonArch) {
        $archInfo = Get-PythonInfo $venvPythonArch
        if ($archInfo -and $archInfo.ArchRank -eq 1) {
            $archOk = $false
            Write-Host "[arch]    .venv Python is $($archInfo.Machine)/$($archInfo.Bits)-bit but this machine is $($archInfo.HostArch) (emulation); delete .venv and rerun with -Install using a native Python 3.12/3.11." -ForegroundColor Yellow
        }
    }
    foreach ($tool in @("ffmpeg", "ffprobe")) {
        $toolCmd = Get-Command $tool -ErrorAction SilentlyContinue
        if ($toolCmd) {
            $toolMachine = Get-ExeMachine $toolCmd.Source
            $hostArch = Get-HostArch
            if ($toolMachine -and $hostArch -and $toolMachine -ne $hostArch) {
                $archOk = $false
                Write-Host "[arch]    $tool ($($toolCmd.Source)) is $toolMachine but this machine is $hostArch (emulation); install a native $hostArch FFmpeg." -ForegroundColor Yellow
            }
        }
    }
    $plain = Test-PlainReelforge $cloneVersion
    $plainOk = $plain.Ok
    if ($plain.Status -eq "missing") {
        Write-Host "[missing] plain 'reelforge' does not resolve on PATH (plugin commands call it); add .venv\Scripts to PATH or run install.ps1." -ForegroundColor Yellow
    } elseif ($plain.Status -eq "broken") {
        Write-Host "[broken]  plain 'reelforge' -> $($plain.Source) exists but 'reelforge --version' fails (plugin commands call it); fix/remove that shim, add .venv\Scripts to PATH or run install.ps1." -ForegroundColor Yellow
    } elseif ($plain.Status -eq "stale") {
        Write-Host "[stale]   plain 'reelforge' -> $($plain.Source) reports $($plain.Version) != clone version $cloneVersion (plugin commands call it); add .venv\Scripts first on PATH or run install.ps1." -ForegroundColor Yellow
    }
    # A prerequisite/plain 'reelforge' that only resolves via this
    # session's PATH (not persisted Machine/User) is a false green:
    # new terminals/apps will not find it.
    $sessionOnly = @()
    foreach ($tool in @("ffmpeg", "ffprobe", "git")) {
        if ((Get-Command $tool -ErrorAction SilentlyContinue) -and -not (Test-PersistedToolDir $tool)) { $sessionOnly += $tool }
    }
    if ($plainOk -and -not (Test-PersistedToolDir "reelforge")) { $sessionOnly += "reelforge" }
    foreach ($tool in $sessionOnly) {
        Write-Host "[session] $tool resolves via this session's PATH, but simulating a new process's persisted PATH (Machine entries first, then User) does not resolve to that same file; new terminals/apps will run a different copy or none. Add its directory to your user PATH ahead of any shadowing entry." -ForegroundColor Yellow
    }
    if ($hasPython -and $hasFfmpeg -and $hasFfprobe -and $hasGit -and $hasReelforge -and $versionOk -and $doctorOk -and $transcribeOk -and $plainOk -and $condaOk -and $reparseOk -and $archOk -and $sessionOnly.Count -eq 0) {
        Write-Host "`nEverything ReelForge needs is installed (CLI/engine check only: this script does not install or verify the Claude Code plugin, so the namespaced /reelforge-claude-code:* commands and the QA hook exist only after /plugin marketplace add rogerpimenteladv/reelforge-claude-code and /plugin install reelforge-claude-code@reelforge inside Claude Code)."
        Restore-InstallerPipEnv $savedPipEnv
        exit 0
    }
    if ($hasPython -and $hasFfmpeg -and $hasFfprobe -and $hasGit) {
        if (-not $hasReelforge) {
            Write-Host "`nPrerequisites are installed, but ReelForge itself is not installed in .venv yet. Run again with -Install."
        } elseif (-not $versionOk) {
            Write-Host "`nReelForge in .venv is stale (version mismatch above). Run again with -Install to update it."
        } elseif ($doctorOk -and $transcribeOk -and $plainOk -and -not $archOk) {
            Write-Host "`nINCOMPLETE: architecture mismatch (see [arch] above); use native-arch Python/FFmpeg, then rerun this check."
            Restore-InstallerPipEnv $savedPipEnv
            exit 2
        } elseif ($doctorOk -and $transcribeOk -and $plainOk -and -not $condaOk) {
            Write-Host "`nINCOMPLETE: .venv depends on a Conda environment (see [conda] above); delete .venv and rerun with -Install outside Conda."
            Restore-InstallerPipEnv $savedPipEnv
            exit 2
        } elseif ($doctorOk -and $transcribeOk -and $plainOk -and -not $reparseOk) {
            Write-Host "`nINCOMPLETE: .venv contains junctions/symlinks inside it (see [link] above); remove .venv manually and rerun with -Install."
            Restore-InstallerPipEnv $savedPipEnv
            exit 2
        } elseif ($doctorOk -and $transcribeOk -and $plainOk -and $sessionOnly.Count -gt 0) {
            Write-Host "`nINCOMPLETE: $($sessionOnly -join ', ') resolve(s) only via this session's PATH (see [session] above); persist the directory in your user PATH, then rerun this check."
            Restore-InstallerPipEnv $savedPipEnv
            exit 2
        } elseif ($doctorOk -and $transcribeOk -and -not $plainOk) {
            Write-Host "`nReelForge is installed in .venv, but plain 'reelforge' is $($plain.Status) on PATH (see above). Add .venv\Scripts first on PATH or run install.ps1."
            Restore-InstallerPipEnv $savedPipEnv
            exit 2
        } elseif ($doctorOk -and -not $transcribeOk) {
            Write-Host "`nReelForge core is installed, but the [transcribe] extra is missing (core-only install). Run again with -Install."
            Restore-InstallerPipEnv $savedPipEnv
            exit 2
        } else {
            Write-Host "`nReelForge in .venv is current, but doctor failed above. Fix the doctor items, then rerun this check."
        }
    } else {
        Write-Host "`nINCOMPLETE: something above is missing. Run again with -Install to install it via winget."
    }
    Restore-InstallerPipEnv $savedPipEnv
    exit 2
}

if ((-not $hasPython -or -not $hasFfmpeg -or -not $hasFfprobe) -and -not $hasWinget) {
    throw "winget was not found and Python/FFmpeg is missing. Install 'App Installer' from the Microsoft Store (or Python/FFmpeg manually), then rerun."
}
if (-not $hasGit -and -not $hasWinget) {
    # Git alone missing must not block the .venv install.
    Write-Host "WARNING: Git not found and winget is unavailable; continuing without Git." -ForegroundColor Yellow
    $incomplete += "Git does not run and winget is unavailable: /plugin marketplace add and the QA hook (Git Bash) will fail until Git for Windows is installed."
}
if (-not $hasGit -and $hasWinget) {
    Write-Host "Installing Git..."
    $wingetExit = Install-WithWinget "Git.Git" "Git" "user" "git"
    if (-not (Test-ToolRuns "git" @("--version"))) {
        Write-Host "WARNING: Git still does not run (winget exit $wingetExit)." -ForegroundColor Yellow
        $incomplete += "Git does not run: /plugin marketplace add and the QA hook (Git Bash) will fail until Git for Windows is installed."
    }
}

if (-not $hasPython) {
    Write-Host "Installing Python 3.12..."
    $wingetExit = Install-WithWinget "Python.Python.3.12" "Python 3.12" "user" "python"
    if (-not (Get-RealPython)) {
        throw "Python 3.11+ still does not resolve after winget (exit $wingetExit). Close and reopen PowerShell, then rerun with -Install; if it persists, install Python 3.12 manually and rerun."
    }
    if ($wingetExit -ne 0) { Write-Host "Python already present (winget exit $wingetExit); continuing because a real Python 3.11+ resolves." }
}
if (-not $hasFfmpeg -or -not $hasFfprobe) {
    Write-Host "Installing FFmpeg..."
    $wingetExit = Install-WithWinget "Gyan.FFmpeg" "FFmpeg" "user" @("ffmpeg", "ffprobe")
    $missing = @(@("ffmpeg", "ffprobe") | Where-Object { -not (Test-ToolRuns $_ @("-version")) })
    if ($missing.Count -gt 0) {
        throw "FFmpeg install did not provide $($missing -join ' and ') on PATH (winget exit $wingetExit). Close and reopen PowerShell, then rerun with -Install; if it persists, install FFmpeg manually so ffmpeg and ffprobe are on PATH."
    }
    if ($wingetExit -ne 0) { Write-Host "FFmpeg already present (winget exit $wingetExit); continuing because ffmpeg and ffprobe resolve." }
}

$doctorExit = 0
# ($savedPipEnv already holds the values cleared before the probes.)
Push-Location -LiteralPath $RepoRoot
try {
    $venvOk = $false
    # Preflight BEFORE any use: a .venv that is a file, or a valid
    # junction to a venv outside the clone, must not reach pip -e.
    if (Test-Path ".venv") {
        $venvPre = Get-Item ".venv" -Force
        if (-not $venvPre.PSIsContainer) {
            throw ".venv exists but is a file, not a directory. Remove/rename it and rerun with -Install."
        }
        if ($venvPre.LinkType -or ($venvPre.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
            throw ".venv is a junction/symlink ($($venvPre.LinkType)) pointing outside the clone; pip would write into its target. Remove the link (not its target) and rerun with -Install."
        }
    }
    if (Test-Path ".venv\Scripts\python.exe") {
        $venvOk = Test-PythonExe ".venv\Scripts\python.exe" @()
        if (-not $venvOk) {
            Write-Host "Existing .venv is broken or Python < 3.11 - recreating it..."
            Remove-BrokenVenv
        }
    } elseif (Test-Path ".venv") {
        # A .venv directory without Scripts\python.exe is broken or
        # incomplete (interrupted creation, partial delete): running
        # `python -m venv .venv` over it would reuse the directory and
        # inherit whatever stale packages it still holds. Treat it as
        # broken and remove it by the same junction-safe path before
        # recreating, exactly like a venv whose python does not run.
        Write-Host "Existing .venv has no Scripts\python.exe - treating it as broken and recreating it..."
        Remove-BrokenVenv
    }
    if (-not $venvOk) {
        Write-Host "Creating .venv..."
        $pythonExe = Get-RealPython
        if (-not $pythonExe) {
            throw "Python 3.11+ was installed but is not on PATH yet. Close and reopen PowerShell, then rerun with -Install."
        }
        $createdInfo = Get-PythonInfo $pythonExe
        if ($createdInfo -and $createdInfo.ArchRank -eq 1) {
            Write-Host "WARNING: creating .venv from a $($createdInfo.Machine)/$($createdInfo.Bits)-bit Python on this $($createdInfo.HostArch) machine (emulation): pip will install $($createdInfo.Machine) wheels and native dependencies may mismatch." -ForegroundColor Yellow
            $incomplete += ".venv was created from a $($createdInfo.Machine)/$($createdInfo.Bits)-bit Python that does not match this machine ($($createdInfo.HostArch)); delete .venv and rerun with -Install using a native Python 3.12/3.11."
        }
        if (Test-CondaPython $pythonExe) {
            Write-Host "WARNING: creating .venv from a Conda Python ($pythonExe): this .venv depends on that Conda environment and breaks if it is deleted/recreated. Prefer a non-Conda Python 3.12/3.11 (rerun outside any Conda environment)." -ForegroundColor Yellow
            $incomplete += ".venv was created from a Conda Python ($pythonExe) and depends on that Conda environment; delete .venv and rerun with -Install outside any Conda environment, using a non-Conda Python 3.12/3.11."
        }
        & $pythonExe -m venv .venv
        Assert-LastExit "python -m venv .venv"
    }
    if ($venvOk) {
        # Reused .venv: a Conda base gets the same INCOMPLETE as at
        # creation time (pyvenv.cfg home -> conda-meta / CONDA_PREFIX),
        # or check/-Install reads green on a venv that breaks when
        # that Conda environment is deleted.
        $venvHome = Get-VenvCondaBase (Get-Location)
        if ($venvHome) {
            Write-Host "WARNING: this .venv was created from a Conda Python ($venvHome) and depends on that Conda environment; it breaks if that environment is deleted/recreated." -ForegroundColor Yellow
            $incomplete += ".venv depends on a Conda environment ($venvHome); delete .venv and rerun with -Install outside any Conda environment, using a non-Conda Python 3.12/3.11."
        }
        # Reused .venv: scan for junctions/symlinks INSIDE it
        # before pip writes through them into a target outside
        # the clone (the top-level .venv link is refused above,
        # and Remove-BrokenVenv already refuses inner links when
        # deleting; a reused venv must not skip the scan).
        $innerReparse = @(Get-VenvInnerReparse (Get-Location).Path)
        if ($innerReparse.Count -gt 0) {
            throw ".venv contains junctions/symlinks inside it (e.g. $($innerReparse[0].FullName)); pip would write into the link target, outside the clone. Remove .venv manually (not the link targets) and rerun with -Install."
        }
        $venvInfo = Get-PythonInfo ".venv\Scripts\python.exe"
        if ($venvInfo -and $venvInfo.ArchRank -eq 1) {
            Write-Host "WARNING: this .venv Python is $($venvInfo.Machine)/$($venvInfo.Bits)-bit but this machine is $($venvInfo.HostArch) (emulation): pip will install $($venvInfo.Machine) wheels and native dependencies may mismatch. Delete .venv and rerun with a native $($venvInfo.HostArch) Python 3.12/3.11." -ForegroundColor Yellow
            $incomplete += ".venv Python architecture $($venvInfo.Machine)/$($venvInfo.Bits)-bit does not match this machine ($($venvInfo.HostArch)); delete .venv and rerun with -Install using a native Python 3.12/3.11."
        }
    }
    $venvVer = Get-PythonVersion ".venv\Scripts\python.exe"
    if ($venvVer -and [version]$venvVer -gt [version]"3.12") {
        Write-Host "WARNING: this .venv uses Python $venvVer (> 3.12); the [transcribe] extra may not" -ForegroundColor Yellow
        Write-Host "install (faster-whisper wheels). Delete .venv and rerun with Python 3.12/3.11 for transcription." -ForegroundColor Yellow
    }
    # Upgrade pip ONLY when absent or older than 23; ensurepip failure
    # is propagated, never swallowed.
    # (Pip env already cleared above, before the Python probes.)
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
    # The .venv exists and pip is present (ensurepip above): now probe
    # the pip config FILE with the .venv interpreter itself.
    Show-PipConfigFileWarning ".venv\Scripts\python.exe"
    if ($null -ne $pipMajor -and $pipMajor -lt 23) {
        $pipUpCode = Invoke-PipRedacted @("-m", "pip", "install", "--no-input", "--upgrade", "pip")
        if ($pipUpCode -ne 0) { throw "pip upgrade failed (exit $pipUpCode); see the output above." }
    }
    $transcribeExit = Invoke-PipRedacted @("-m", "pip", "install", "--no-input", "-e", ".[transcribe]")
    if ($transcribeExit -eq 0) {
        $prevEAP = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            & ".venv\Scripts\python.exe" -c "import faster_whisper" 2>$null
            if ($LASTEXITCODE -ne 0) {
                Write-Host "WARNING: pip reported success for [transcribe] but faster_whisper does not import (PIP_NO_DEPS or a pip config no-deps can cause this)." -ForegroundColor Yellow
                $transcribeExit = 1
            }
        } catch { $transcribeExit = 1 } finally { $ErrorActionPreference = $prevEAP }
    }
    if ($transcribeExit -ne 0) {
        Write-Host "WARNING: the [transcribe] extra could not be installed in this .venv." -ForegroundColor Yellow
        Write-Host "Installing the core package instead: editing/rendering works, but transcription" -ForegroundColor Yellow
        Write-Host "(faster-whisper) will be UNAVAILABLE until the extra installs (Python 3.11-3.12)." -ForegroundColor Yellow
        $incomplete += "Transcription extra ([transcribe]/faster-whisper) not installed in .venv; core package only."
        $coreCode = Invoke-PipRedacted @("-m", "pip", "install", "--no-input", "-e", ".")
        if ($coreCode -ne 0) { throw "pip install -e . (core fallback) failed (exit $coreCode); see the output above." }
    }
    # Verify the installed CLI version against this clone: a pip
    # config target/prefix/root can redirect the editable install
    # and leave a stale reelforge.exe in .venv that passes doctor.
    $cloneVersion = $null
    $m = Select-String -Path "pyproject.toml" -Pattern '^version\s*=\s*"([^"]+)"' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($m) { $cloneVersion = $m.Matches[0].Groups[1].Value }
    $installedVersion = $null
    if (Test-Path ".venv\Scripts\reelforge.exe") {
        $prevEAP = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $installedVersion = (& ".venv\Scripts\reelforge.exe" --version 2>$null)
            if ($LASTEXITCODE -ne 0) { $installedVersion = $null }
        } catch { $installedVersion = $null } finally { $ErrorActionPreference = $prevEAP }
    }
    if (-not $installedVersion -or ($cloneVersion -and "$installedVersion".Trim() -ne $cloneVersion)) {
        Write-Host "WARNING: .venv reelforge --version reports '$installedVersion', not this clone's $cloneVersion (a pip config target/prefix/root may have redirected the install)." -ForegroundColor Yellow
        $incomplete += "Installed reelforge version '$installedVersion' != clone version $cloneVersion; check pip config target/prefix/root (pip config list) and rerun with -Install."
    }
    Restore-InstallerPipEnv $savedPipEnv
    $savedPipEnv = $null
    # Re-clear for the doctor probe; the finally restores at the end.
    $savedPipEnv = Clear-InstallerPipEnv
    Write-Host "`nRunning reelforge doctor:"
    # Capture the doctor exit instead of throwing on it: the closing
    # instructions and the INCOMPLETE summary below must still print.
    if (Test-Path ".venv\Scripts\reelforge.exe") {
        try { & ".venv\Scripts\reelforge.exe" doctor; $doctorExit = $LASTEXITCODE }
        catch { $doctorExit = 1 }
    } else {
        Write-Host "WARNING: .venv\Scripts\reelforge.exe was not created; doctor cannot run." -ForegroundColor Yellow
        $doctorExit = 1
    }
} finally {
    Restore-InstallerPipEnv $savedPipEnv
    Pop-Location
}

Write-Host "`nDone. The CLI lives in .venv\Scripts\reelforge.exe; the plugin commands call plain 'reelforge',"
Write-Host "so either add .venv\Scripts to your PATH or also run install.ps1 (pip --user + persistent PATH)."
Write-Host "Close and reopen Claude Code Desktop and open this folder. Inside this clone the"
Write-Host "short form works: /edit-video (plain /doctor is Claude Code's built-in diagnostic,"
Write-Host "NOT ReelForge; in clone-only mode run '.venv\Scripts\reelforge.exe doctor' instead)."
Write-Host "The namespaced commands and the QA hook are plugin components this script does"
Write-Host "NOT install: inside Claude Code run /plugin marketplace add rogerpimenteladv/reelforge-claude-code"
Write-Host "then /plugin install reelforge-claude-code@reelforge, and only then"
Write-Host "/reelforge-claude-code:doctor and /reelforge-claude-code:onboard exist."
if ($doctorExit -ne 0) {
    $incomplete += "reelforge doctor failed (exit $doctorExit): fix the items it reported, then rerun '.venv\Scripts\reelforge.exe doctor'."
}
$plain = Test-PlainReelforge $cloneVersion
if ($plain.Ok -and -not (Test-PersistedToolDir "reelforge")) {
    $incomplete += "Plain 'reelforge' ($($plain.Source)) does not resolve to that file under the persisted Machine-then-User PATH order: add its directory to your user PATH ahead of any shadowing entry or also run install.ps1, then reopen the app, or plugin commands will fail in new terminals/apps."
}
foreach ($tool in @("ffmpeg", "ffprobe", "git")) {
    if ((Get-Command $tool -ErrorAction SilentlyContinue) -and -not (Test-PersistedToolDir $tool)) {
        $incomplete += "$tool does not resolve to this session's copy under the persisted Machine-then-User PATH order: add its directory to your user PATH ahead of any shadowing entry or new terminals/apps will run a different copy or none."
    }
}
if ($plain.Status -eq "missing") {
    $incomplete += "Plain 'reelforge' does not resolve on PATH, and the plugin commands call it: add .venv\Scripts to your PATH or also run install.ps1, then reopen the app."
} elseif ($plain.Status -eq "broken") {
    $incomplete += "[broken] Plain 'reelforge' -> $($plain.Source) exists on PATH but 'reelforge --version' fails, and the plugin commands call it: fix/remove that shim, add .venv\Scripts first on your PATH or also run install.ps1, then reopen the app."
} elseif ($plain.Status -eq "stale") {
    $incomplete += "[stale] Plain 'reelforge' -> $($plain.Source) reports $($plain.Version) != clone version $cloneVersion, and the plugin commands call it: add .venv\Scripts first on your PATH or also run install.ps1, then reopen the app."
}
foreach ($tool in @("ffmpeg", "ffprobe")) {
    $toolCmd = Get-Command $tool -ErrorAction SilentlyContinue
    if ($toolCmd) {
        $toolMachine = Get-ExeMachine $toolCmd.Source
        $hostArch = Get-HostArch
        if ($toolMachine -and $hostArch -and $toolMachine -ne $hostArch) {
            $incomplete += "$tool architecture $toolMachine does not match this machine ($hostArch): it runs via emulation; install a native $hostArch FFmpeg and rerun with -Install."
        }
    }
}
if ($incomplete.Count -gt 0) {
    Write-Host "`nINCOMPLETE SETUP - if doctor failed above, the CLI is NOT fully working yet; these items still need attention:" -ForegroundColor Yellow
    foreach ($item in $incomplete) { Write-Host "  - $item" -ForegroundColor Yellow }
    exit 2
}
} finally {
    Restore-OriginalPath
}
