# ReelForge for Claude Code - Windows installer (usually no admin required;
# winget installs are user-scope first, and only the no-scope retry of a
# package whose installer demands elevation may prompt for admin)
# The whole installer runs inside a scriptblock invoked with & :
# under `irm ... | iex` function/variable definitions then live in
# the scriptblock's scope and vanish with it, instead of leaking
# into the user's session. `exit 2` (file mode) still exits the
# process; `return` + $global:LASTEXITCODE = 2 (iex mode) still
# returns to the user's prompt with the code set.
$__reelforgeInstaller = {
    # Under `irm ... | iex` this runs in the user's session: save their
    # $ErrorActionPreference and restore it in the finally below, on
    # success, return and throw alike, instead of leaving it at "Stop".
    $__reelforgePrevEAP = $ErrorActionPreference
    $__reelforgeSavedPipEnv = $null
    # Save the session PATH before Refresh-Path rewrites it: under
    # `irm ... | iex` the rewrite (Machine+User merge, relative/empty
    # entries dropped) must not leak into the user's session. The
    # outer finally restores the original PATH on success, return
    # and throw alike, keeping only the promised scripts-dir prepend.
    $__reelforgePrevPathSet = Test-Path Env:Path
    $__reelforgePrevPath = $env:Path
    $__reelforgeSessionPrepend = $null
    try {
    $ErrorActionPreference = "Stop"
    # Inner try: its finally restores the pip env vars cleared below on
    # every exit path; the outer finally restores $ErrorActionPreference.
    try {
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
    # Sanitize/merge PATH BEFORE the first external probe (git /
    # python / ffmpeg / winget): with the inherited PATH a relative
    # entry would resolve a planted git.exe/python.exe/ffmpeg.exe
    # from the installer cwd before any validation.
    Refresh-Path
    # PIP_REQUIRE_VIRTUALENV / PIP_USER / PYTHONNOUSERSITE / PYTHONHOME /
    # PYTHONPATH inherited from
    # the user's environment silently break this install (pip refuses a
    # non-venv install, forces --user inside a venv, or disables the user
    # site pip is installing into) with no hint why. Save and clear them
    # for the installer's own pip invocations only, then
    # restore them exactly (unset stays unset) -- under `irm ... | iex`
    # the user's session must end up as it started, throw paths included.
    function Clear-InstallerPipEnv {
        # Also PYTHONUSERBASE (moves the user site away from the
        # persisted Scripts dir) and the pip constraint/binary
        # variables that can break or redirect the pinned install.
        # PYTHONSAFEPATH is SET to 1 (env form of `python -P`, so a
        # module in the cwd cannot hijack probes/pip/reelforge)
        # and restored to its saved value afterwards.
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
        # with no env var at all: surface what pip itself reports. ONLY
        # called with the resolved interpreter once pip is bootstrapped:
        # probing a raw "python"/"py" here opened the Microsoft Store
        # stub, never tried py when the stub existed, and read the wrong
        # (non-venv) config. The env-var warning above stays early; this
        # probe waits. Returns the reported lines so the resolved-path
        # check below can blame a config target/prefix/root (which
        # redirects where pip installs) instead of only PATH shadowing.
        if (-not $pythonExe -or -not (Test-Path -LiteralPath $pythonExe)) { return }
        $cfg = @()
        $prev = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $cfg = @(& $pythonExe -m pip config list 2>$null | ForEach-Object { "$_" })
            if ($LASTEXITCODE -eq 0 -and $cfg.Count -gt 0) {
                Write-Host "WARNING: pip config file settings are in effect for ${pythonExe}:" -ForegroundColor Yellow
                foreach ($line in $cfg) { Write-Host ("  " + (($line -replace "`t", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1') -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1')) -ForegroundColor Yellow }
                Write-Host "If the install fails or installs an unexpected build, check that pip config (pip config list) and rerun." -ForegroundColor Yellow
            } else { $cfg = @() }
        } catch { $cfg = @() } finally { $ErrorActionPreference = $prev }
        return $cfg
    }
    # Clear before the first Python probe and keep cleared until the
    # finally at the end (the mid-script restore below re-clears at once
    # for the verification probes): PYTHONHOME/PYTHONPATH would otherwise
    # poison Test-Python/Get-RealPython before pip ever runs.
    # Warn BEFORE clearing, or the cleared variables could never
    # be reported; the warning only reads the environment.
    Show-CustomPipIndexWarning
    $__reelforgeSavedPipEnv = Clear-InstallerPipEnv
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
    function Test-CondaPython($exe) {
        # A Conda python has sys.prefix == sys.base_prefix yet lives in
        # a deletable environment: conda-meta under its prefix, or its
        # prefix is the active $env:CONDA_PREFIX. Probe under Continue
        # + try/catch and decide only by exit code (PS 5.1 / Stop).
        $prev = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            & $exe -c "import os,sys; raise SystemExit(0 if (os.path.isdir(os.path.join(sys.prefix,'conda-meta')) or (os.environ.get('CONDA_PREFIX') and os.path.normcase(os.path.abspath(sys.prefix)) == os.path.normcase(os.path.abspath(os.environ['CONDA_PREFIX'])))) else 1)" 2>$null
            return ($LASTEXITCODE -eq 0)
        } catch {
            return $false
        } finally {
            $ErrorActionPreference = $prev
        }
    }
    function Test-VenvPython($exe) {
        $prev = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            & $exe -c "import sys; raise SystemExit(0 if sys.prefix != sys.base_prefix else 1)" 2>$null
            return ($LASTEXITCODE -eq 0)
        } catch {
            return $false
        } finally {
            $ErrorActionPreference = $prev
        }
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
    function Get-ExeMachine($path) {
        # PE header machine type (0x8664 amd64, 0xAA64 arm64,
        # 0x14c x86): an x64 ffmpeg on ARM64 Windows runs emulated
        # and nothing else in this installer would ever say so.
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
    function Get-RealPython {
        # Collect EVERY candidate (py launcher + every python on PATH)
        # before choosing: returning the launcher's 3.13/3.14 first used
        # to skip a permanent 3.12/3.11 that only exists on PATH, forcing
        # the core-only [transcribe] fallback. Preference: native-arch
        # first, then permanent 3.12, then 3.11 (the [transcribe]
        # wheel range), then the newest permanent; venv/Conda only
        # as a last resort, ranked the same way (never first-found).
        $script:ArchMismatch = $null
        $permanent = @()
        $fallback = @()
        $seen = @{}
        $candidates = @()
        $pyCmd = Get-Command py -CommandType Application -ErrorAction SilentlyContinue
        if ($pyCmd) {
            foreach ($ver in @("-3.12", "-3.11", "-3")) {
                if (Test-Python "py" @($ver)) {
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
            if (-not (Test-Python $candidate @())) { continue }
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
            $script:ArchMismatch = "Python architecture $($chosen.Machine)/$($chosen.Bits)-bit does not match this machine ($($chosen.HostArch)): it runs via emulation and pip installed $($chosen.Machine) wheels; rerun with a native $($chosen.HostArch) Python 3.12/3.11."
        }
        return $chosen.Path
    }
    function Install-WithWinget($id, $label, $scope, $verifyCommand) {
        if (-not (Get-Command winget -CommandType Application -ErrorAction SilentlyContinue)) {
            throw "winget not found, so $label cannot be installed automatically. Install 'App Installer' from the Microsoft Store (or $label manually), then rerun this installer."
        }
        # Out-Host: keep winget's stdout out of this function's return value.
        $wingetArgs = @("install", "-e", "--id", $id, "--source", "winget",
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
            # --scope user is not supported by every package/installer:
            # retry once without a scope before giving up on $label.
            Write-Host "winget --scope $scope did not provide $label (exit $exitCode); retrying without a scope (this retry may prompt for administrator approval)..." -ForegroundColor Yellow
            & $wingetCmd.Source install -e --id $id --source winget --accept-source-agreements --accept-package-agreements | Out-Host
            $exitCode = $LASTEXITCODE
            Refresh-Path
        } elseif ($scope -and $exitCode -ne 0 -and $verifyCommand -and -not $verifyRuns -and $shadowedTools.Count -gt 0) {
            Write-Host "Not retrying winget without a scope for $label`: a working $($shadowedTools -join ', ') already exists on PATH, shadowed by a broken shim earlier on PATH (see the warning above). Remove/reorder the broken PATH entry - reinstalling, even as administrator, will not fix the shadow." -ForegroundColor Yellow
        }
        # winget also returns non-zero when the package is already
        # installed / no upgrade applies, so a non-zero exit is only
        # tolerated by the caller AFTER it verifies the binary resolves.
        return $exitCode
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
    $incomplete = @()
    if (-not (Test-ToolRuns "git" @("--version"))) {
        if (-not (Get-Command winget -CommandType Application -ErrorAction SilentlyContinue)) {
            # Git is only needed for marketplace/hook: never abort the whole
            # install (Python/FFmpeg may already be present) for lack of winget.
            Write-Host "WARNING: Git not found and winget is unavailable; continuing without Git. Install Git for Windows manually before /plugin marketplace add." -ForegroundColor Yellow
            $gitExit = -1
        } else {
        Write-Host "Git not found - installing via winget (the plugin marketplace clones via Git, and the QA hook needs Git Bash)..." -ForegroundColor Cyan
        $gitExit = Install-WithWinget "Git.Git" "Git" "user" "git"
        }
        if (-not (Test-ToolRuns "git" @("--version"))) {
            Write-Host "WARNING: Git still does not run (winget exit $gitExit). Install Git for Windows manually before /plugin marketplace add, or that step will fail." -ForegroundColor Yellow
            $incomplete += "Git does not run: /plugin marketplace add and the QA hook (Git Bash) will fail until Git for Windows is installed."
        }
    }
    if ($env:VIRTUAL_ENV) {
        # An active venv wins over every other Python: pip without --user
        # must land in THAT venv, never in a system Python found on PATH.
        $venvPython = Join-Path $env:VIRTUAL_ENV "Scripts\python.exe"
        if (-not (Test-Path -LiteralPath $venvPython) -or -not (Test-Python $venvPython @())) {
            throw "A virtualenv is active ($env:VIRTUAL_ENV) but $venvPython is missing or older than Python 3.11. Run 'deactivate' and rerun the installer for a permanent user install, or activate a Python 3.11+ venv."
        }
        $python = $venvPython
        Write-Host "Active venv detected: installing into $python (not persisted to the user PATH)." -ForegroundColor Yellow
        $venvInfo = Get-PythonInfo $python
        if ($venvInfo -and $venvInfo.ArchRank -eq 1) {
            Write-Host "WARNING: that venv Python is $($venvInfo.Machine)/$($venvInfo.Bits)-bit but this machine is $($venvInfo.HostArch) (emulation): pip will install $($venvInfo.Machine) wheels and native dependencies may mismatch. Prefer a native $($venvInfo.HostArch) Python 3.12/3.11." -ForegroundColor Yellow
            $script:ArchMismatch = "venv Python architecture $($venvInfo.Machine)/$($venvInfo.Bits)-bit does not match this machine ($($venvInfo.HostArch)): it runs via emulation and pip installed $($venvInfo.Machine) wheels; rerun with a native $($venvInfo.HostArch) Python 3.12/3.11."
        }
    } else {
        $python = Get-RealPython
    }
    $isVenv = [bool]$env:VIRTUAL_ENV
    if (-not $python) {
        Write-Host "Missing Python 3.11+ - installing via winget..." -ForegroundColor Cyan
        $wingetExit = Install-WithWinget "Python.Python.3.12" "Python 3.12" "user" "python"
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
        # A Conda python (conda-meta / active CONDA_PREFIX) is the same:
        # its environment is deletable, so never persist its Scripts.
        $venvProbe = (& $python -c "import sys; print('1' if sys.prefix != sys.base_prefix else '0')")
        if ($LASTEXITCODE -eq 0 -and "$venvProbe".Trim() -eq "1") {
            $isVenv = $true
            Write-Host "Detected a venv Python on PATH ($python) without VIRTUAL_ENV: installing into that venv (no --user, not persisted to the user PATH). Deactivate/remove it from PATH and rerun for a permanent user install." -ForegroundColor Yellow
        } elseif (Test-CondaPython $python) {
            $isVenv = $true
            Write-Host "Detected a Conda Python ($python): installing into that Conda environment (no --user, not persisted to the user PATH). Run 'conda deactivate' and rerun outside any Conda environment for a permanent user install." -ForegroundColor Yellow
        }
    }
    if (-not (Test-ToolRuns "ffmpeg" @("-version")) -or
        -not (Test-ToolRuns "ffprobe" @("-version"))) {
        Write-Host "Missing FFmpeg/FFprobe - installing via winget (once)..." -ForegroundColor Cyan
        $wingetExit = Install-WithWinget "Gyan.FFmpeg" "FFmpeg" "user" @("ffmpeg", "ffprobe")
        $missing = @(@("ffmpeg", "ffprobe") | Where-Object { -not (Test-ToolRuns $_ @("-version")) })
        if ($missing.Count -gt 0) {
            throw "FFmpeg install did not provide $($missing -join ' and ') on PATH (winget exit $wingetExit). Close and reopen PowerShell, then rerun the installer; if it persists, install FFmpeg manually so ffmpeg and ffprobe are on PATH."
        }
        if ($wingetExit -ne 0) { Write-Host "FFmpeg already present (winget exit $wingetExit); continuing because ffmpeg and ffprobe resolve." }
    }
    if ($script:ArchMismatch) { $incomplete += $script:ArchMismatch }
    foreach ($tool in @("ffmpeg", "ffprobe")) {
        $toolCmd = Get-Command $tool -ErrorAction SilentlyContinue
        if ($toolCmd) {
            $toolMachine = Get-ExeMachine $toolCmd.Source
            $hostArch = Get-HostArch
            if ($toolMachine -and $hostArch -and $toolMachine -ne $hostArch) {
                Write-Host "WARNING: $tool ($($toolCmd.Source)) is $toolMachine but this machine is $hostArch (emulation)." -ForegroundColor Yellow
                $incomplete += "$tool architecture $toolMachine does not match this machine ($hostArch): it runs via emulation; install a native $hostArch FFmpeg and rerun."
            }
        }
    }
    foreach ($tool in @("git", "ffmpeg", "ffprobe")) {
        $toolArgs = if ($tool -eq "git") { @("--version") } else { @("-version") }
        if ((Test-ToolRuns $tool $toolArgs) -and -not (Test-PersistedToolDir $tool)) {
            $toolCmd = Get-Command $tool -ErrorAction SilentlyContinue
            Write-Host "WARNING: $tool resolves via this session's PATH ($($toolCmd.Source)), but simulating a new process's persisted PATH (Machine entries first, then User) does not resolve to that same file: new terminals/apps will run a different copy or none at all." -ForegroundColor Yellow
            $incomplete += "$tool does not resolve to $($toolCmd.Source) under the persisted Machine-then-User PATH order: add its directory to your user PATH ahead of any shadowing entry (or remove the shadowing copy / install $tool normally) or new terminals/apps will not find this copy."
        }
    }
    # Python 3.11-3.12 is the supported range for the [transcribe] extra
    # (faster-whisper wheels). A newer Python is NOT rejected: try the
    # extra, and if it cannot install, fall back to the core package with
    # a clear warning instead of aborting the whole install.
    $pyVersion = (& $python -c "import sys; print('{0}.{1}'.format(sys.version_info.major, sys.version_info.minor))").Trim()
    $pipArgs = @("-m", "pip", "install", "--no-input", "--upgrade")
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
    # (Pip env already cleared above, before the Python probes.)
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
    # $python is resolved and pip exists (bootstrapped above): now probe
    # the pip config FILE with that exact interpreter, keeping the
    # reported lines for the resolved-path check at the end.
    $pipConfigLines = @(Show-PipConfigFileWarning $python)
    if ($pipMajor -lt 23) {
        Write-Host "pip $pipMajor is older than 23 - upgrading it first..." -ForegroundColor Cyan
        $prevUp = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $upLines = @(& $python @pipArgs pip 2>&1 | ForEach-Object { "$_" })
            $upCode = $LASTEXITCODE
        } catch { $upLines = @("$($_.Exception.Message)"); $upCode = 1 }
        finally { $ErrorActionPreference = $prevUp }
        foreach ($line in $upLines) { Write-Host ($line -replace "`t", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1' -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1') }
        if ($upCode -ne 0) { throw "pip upgrade failed (exit $upCode). Fix the error above and rerun the installer." }
    }
    # Pin to this plugin's version so CLI and plugin cannot skew. The
    # "latest" fallback is ONLY for a pin that does not exist on the index
    # yet ("No matching distribution"): any other pip failure (network,
    # auth, a broken custom index, a build error) must surface as itself,
    # never be masked by silently installing a different version.
    function Invoke-PipInstall($spec) {
        # Capture output so the failure can be classified; print it either
        # way so the original pip error is never swallowed. PS 5.1 turns
        # redirected native stderr into ErrorRecords under Stop, so probe
        # under Continue and decide only by exit code.
        $prev = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $lines = @(& $python @pipArgs $spec 2>&1 | ForEach-Object { "$_" })
            $code = $LASTEXITCODE
        } catch {
            $lines = @("$($_.Exception.Message)"); $code = 1
        } finally { $ErrorActionPreference = $prev }
        foreach ($line in $lines) { Write-Host ($line -replace "`t", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1' -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1') }
        return [pscustomobject]@{ ExitCode = $code; Output = ($lines -join "`n") }
    }
    function Test-PipVersionMissing($result) {
        # Only OUR pin missing counts: a dependency without a wheel
        # produces the same pip phrases naming the dependency.
        return ($result.Output -match "No matching distribution found for reelforge-claude-code[^\n]*==" -or
                $result.Output -match "Could not find a version that satisfies the requirement reelforge-claude-code[^\n]*==")
    }
    $transcribeOk = $false
    $pipResult = Invoke-PipInstall "reelforge-claude-code[transcribe]==6.4.67"
    if ($pipResult.ExitCode -eq 0) {
        $transcribeOk = $true
    } elseif (Test-PipVersionMissing $pipResult) {
        # Fail closed: never silently install a different version
        # than the pinned one. Opt in with REELFORGE_ALLOW_LATEST=1.
        if ($env:REELFORGE_ALLOW_LATEST -eq "1") {
            Write-Host "Pinned 6.4.67 not on the index yet; REELFORGE_ALLOW_LATEST=1 set, trying latest [transcribe]..." -ForegroundColor Yellow
            $pipResult = Invoke-PipInstall "reelforge-claude-code[transcribe]"
            if ($pipResult.ExitCode -eq 0) { $transcribeOk = $true }
        } else {
            Write-Host "Pinned 6.4.67 is not on the index yet; NOT falling back to latest (set REELFORGE_ALLOW_LATEST=1 to accept a different version)." -ForegroundColor Yellow
        }
    }
    if ($transcribeOk) {
        $prev = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            & $python -c "import faster_whisper" 2>$null
            if ($LASTEXITCODE -ne 0) {
                Write-Host "WARNING: pip reported success for [transcribe] but faster_whisper does not import (PIP_NO_DEPS or a pip config no-deps can cause this)." -ForegroundColor Yellow
                $transcribeOk = $false
            }
        } catch { $transcribeOk = $false } finally { $ErrorActionPreference = $prev }
    }
    if (-not $transcribeOk) {
        Write-Host "WARNING: reelforge-claude-code[transcribe] could not be installed on Python $pyVersion." -ForegroundColor Yellow
        Write-Host "Installing the core package instead: editing/rendering works, but transcription" -ForegroundColor Yellow
        Write-Host "(faster-whisper) will be UNAVAILABLE until the extra is installed on Python 3.11-3.12." -ForegroundColor Yellow
        $incomplete += "Transcription extra ([transcribe]/faster-whisper) not installed on Python $pyVersion; core package only."
        $pipResult = Invoke-PipInstall "reelforge-claude-code==6.4.67"
        if ($pipResult.ExitCode -ne 0 -and (Test-PipVersionMissing $pipResult)) {
            if ($env:REELFORGE_ALLOW_LATEST -eq "1") {
                Write-Host "Pinned 6.4.67 not on the index yet; REELFORGE_ALLOW_LATEST=1 set, trying latest core package..." -ForegroundColor Yellow
                $pipResult = Invoke-PipInstall "reelforge-claude-code"
            } else {
                Write-Host "Pinned 6.4.67 is not on the index yet; NOT falling back to latest (set REELFORGE_ALLOW_LATEST=1 to accept a different version)." -ForegroundColor Yellow
            }
        }
        if ($pipResult.ExitCode -ne 0) {
            throw "INCOMPLETE INSTALL: pip install of the core package failed (exit $($pipResult.ExitCode)); original pip error above. Not falling back to a different version - fix the pip error (index/network/auth) and rerun the installer."
        }
    }
    Restore-InstallerPipEnv $__reelforgeSavedPipEnv
    $__reelforgeSavedPipEnv = $null
    # Re-clear for the verification probes below (scripts dir, --version,
    # doctor): the outer finally restores the user's values at the end.
    $__reelforgeSavedPipEnv = Clear-InstallerPipEnv
    # pip --user puts reelforge.exe in the user Scripts folder, which is often
    # NOT on PATH: add it persistently (user scope) and to this session.
    $scriptsPathPersistable = $true
    foreach ($__rfDirVar in @("APPDATA", "LOCALAPPDATA", "USERPROFILE")) {
        $__rfSessionDir = [System.Environment]::GetEnvironmentVariable($__rfDirVar)
        $__rfPersistedDir = [System.Environment]::GetEnvironmentVariable($__rfDirVar, "User")
        if ($__rfSessionDir -and $__rfPersistedDir -and $__rfSessionDir.TrimEnd("\").ToLower() -ne $__rfPersistedDir.TrimEnd("\").ToLower()) {
            Write-Host "WARNING: $__rfDirVar in this session differs from the persisted user value; the install may land somewhere new processes do not look." -ForegroundColor Yellow
        }
    }
    if ($isVenv) {
        # Installed into the venv (no --user): its Scripts dir is where
        # reelforge.exe is, and it must NOT be persisted to the user PATH
        # (a deleted venv would leave a phantom entry).
        $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts'))").Trim()
        Write-Host "Installed into the venv ($scripts); not persisting it to the user PATH." -ForegroundColor Yellow
        $incomplete += "Installed into a venv ($scripts): PATH was not persisted, so plain 'reelforge' will not resolve in new terminals/apps and the absolute MCP registration points inside a deletable venv. Deactivate (or 'conda deactivate', outside any Conda environment) and rerun for a permanent user install."
    } else {
        $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))").Trim()
        # A ';' or newline in the scripts dir cannot be a PATH entry
        # (';' is the separator), and a literal %VAR% would be expanded
        # by the ExpandString registry kind into a different path:
        # persisting any of those writes a broken PATH. Refuse to
        # persist, report INCOMPLETE with the manual instruction, and
        # never declare success for plain 'reelforge'.
        if ($scripts -match '[;\r\n]' -or $scripts -match '%[^%\r\n;]+%' -or $scripts -notmatch '^[A-Za-z]:[\\/]') {
            $scriptsPathPersistable = $false
            Write-Host "WARNING: the scripts dir '$scripts' contains ';', a newline or a literal %VAR%, or is not a drive-letter path (UNC/relative), so it cannot be persisted as a user PATH entry; PATH was NOT persisted." -ForegroundColor Yellow
            $incomplete += "PATH was not persisted: the scripts dir '$scripts' contains ';', a newline or a literal %VAR%, which breaks PATH entries (the ExpandString registry value would expand %VAR%). Manually reinstall Python/ReelForge under a path without ';', newline or %VAR% (or always invoke the absolute path '$scripts\reelforge.exe'); plain 'reelforge' will not resolve in new terminals/apps until then."
        }
        if ($scriptsPathPersistable) {
        # Read the RAW registry value: GetEnvironmentVariable returns it
        # expanded, and writing that back would freeze %USERPROFILE%-style
        # entries into absolute paths.
        # CreateSubKey (not OpenSubKey, which returns $null when the key
        # is absent and then errors raw on GetValue); dispose in finally.
        $envKey = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey("Environment")
        if (-not $envKey) { throw "Could not open or create HKCU\Environment to persist the user PATH; add $scripts to your user PATH manually and rerun." }
        try {
            $userPath = $envKey.GetValue("Path", "", [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            if (-not $userPath) { $userPath = "" }
            $pathKind = $null
            try { $pathKind = $envKey.GetValueKind("Path") } catch { $pathKind = $null }
            $norm = { param($e) $e.Trim().TrimEnd("\").ToLower() }
            # PREPEND (segment-exact comparison, never a substring/wildcard
            # match): an older reelforge.exe earlier on PATH must not shadow
            # the one just installed. Other entries keep their order; empty
            # entries (which mean "current directory") are dropped.
            $restUserPath = @($userPath -split ";" | Where-Object { $_ -and (& $norm $_) -ne (& $norm $scripts) })
            $newUserPath = if ($userPath.TrimEnd(";")) { (@($scripts) + $restUserPath) -join ";" } else { $scripts }
            # A REG_SZ Path containing %VAR% is never expanded by Windows:
            # normalize the kind to ExpandString even when the value itself
            # is unchanged, or those entries stay literal and broken.
            $kindNeedsFix = ($newUserPath -match "%" -and
                $pathKind -ne [Microsoft.Win32.RegistryValueKind]::ExpandString)
            if ($newUserPath -ne $userPath -or $kindNeedsFix) {
                $envKey.SetValue("Path", $newUserPath, [Microsoft.Win32.RegistryValueKind]::ExpandString)
                if ($newUserPath -ne $userPath) {
                    Write-Host "Put $scripts first on your user PATH (persistent)." -ForegroundColor Cyan
                } else {
                    Write-Host "Normalized your user PATH registry type to ExpandString so its %VAR% entries expand." -ForegroundColor Cyan
                }
                # Broadcast WM_SETTINGCHANGE: writing the registry alone does not
                # update Explorer's environment block, so apps reopened from
                # Explorer would keep the old PATH until logoff/logon.
                try {
                    if (-not ("ReelForgeEnvBroadcast" -as [type])) {
                        Add-Type -Namespace ReelForge -Name EnvBroadcast -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", SetLastError = true, CharSet = System.Runtime.InteropServices.CharSet.Auto)]
public static extern System.IntPtr SendMessageTimeout(System.IntPtr hWnd, uint Msg, System.UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out System.UIntPtr lpdwResult);
'@
                    }
                    $result = [UIntPtr]::Zero
                    $broadcast = [ReelForge.EnvBroadcast]::SendMessageTimeout([IntPtr]0xffff, 0x001A, [UIntPtr]::Zero, "Environment", 0x0002, 5000, [ref]$result)
                    if ($broadcast -eq [IntPtr]::Zero) {
                        # Zero return = broadcast failed/timed out:
                        # same consequence as the catch below, not
                        # a silently persisted PATH.
                        throw "SendMessageTimeout returned zero"
                    }
                } catch {
                    Write-Host "WARNING: could not broadcast the PATH change; log off and back on (or reboot) if new apps still do not resolve 'reelforge'." -ForegroundColor Yellow
                    $incomplete += "PATH was written to the registry but the WM_SETTINGCHANGE broadcast failed: log off/logon may be needed before new apps resolve plain 'reelforge'."
                }
            }
        } finally {
            $envKey.Dispose()
        }
        # Machine PATH precedes User PATH in every new process: an older
        # reelforge.exe in a Machine entry shadows the one just installed
        # no matter how the user PATH is ordered, and the session check
        # below cannot see it (this session's PATH was just rewritten).
        $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
        # PATHEXT matters: a reelforge.cmd/.bat in a Machine entry wins
        # over the user reelforge.exe in every new process too. PowerShell
        # also resolves .ps1 scripts regardless of PATHEXT, so always
        # check .PS1 even when PATHEXT does not list it.
        $pathextRaw = [System.Environment]::GetEnvironmentVariable("PATHEXT", "Machine")
        if (-not $pathextRaw) { $pathextRaw = [System.Environment]::GetEnvironmentVariable("PATHEXT", "User") }
        $pathExts = @($pathextRaw -split ";" | Where-Object { $_ })
        if ($pathExts.Count -eq 0) { $pathExts = @(".EXE", ".CMD", ".BAT") }
        if ($pathExts -notcontains ".PS1") { $pathExts += ".PS1" }
        foreach ($entry in @($machinePath -split ";" | Where-Object { $_ })) {
            $cleanEntry = $entry.Trim().Trim('"')
            $expandedEntry = [Environment]::ExpandEnvironmentVariables($cleanEntry)
            if ($expandedEntry -notmatch '^[A-Za-z]:[\\/]') { continue }
            foreach ($ext in $pathExts) {
                $candidate = Join-Path $expandedEntry ("reelforge" + $ext.ToLower())
                if ((Test-Path -LiteralPath $candidate) -and ((& $norm $expandedEntry) -ne (& $norm $scripts))) {
                    Write-Host "WARNING: $candidate (Machine PATH) shadows the just-installed reelforge in every new terminal/app." -ForegroundColor Yellow
                    $incomplete += "Machine PATH shadow: $candidate wins over $scripts\reelforge.exe in new processes. Remove/reorder that Machine PATH entry (requires admin) or delete the old install, then open a new terminal."
                }
            }
        }
        }
    }
    # The venv Scripts dir gets the same separator check for the
    # session PATH below (it is never persisted, but prepending a
    # ';'-containing dir would corrupt this session's PATH too).
    if ($isVenv -and ($scripts -match '[;\r\n]' -or $scripts -match '%[^%\r\n;]+%' -or $scripts -notmatch '^[A-Za-z]:[\\/]')) {
        $scriptsPathPersistable = $false
    }
    $normSeg = { param($e) $e.Trim().TrimEnd("\").ToLower() }
    if ($scriptsPathPersistable) {
        $restSessionPath = @($env:Path -split ";" | Where-Object { $_ -and (& $normSeg $_) -ne (& $normSeg $scripts) })
        $env:Path = (@($scripts) + $restSessionPath) -join ";"
        $__reelforgeSessionPrepend = $scripts
    }
    # A pip config target/prefix/root redirects where pip installs, so
    # the exe never lands in $scripts: when pip config was reported
    # above, name that as the likely cause instead of only accusing an
    # older install of shadowing it on PATH. (The PIP_TARGET/PIP_PREFIX/
    # PIP_ROOT env vars are already cleared; a config FILE is not.)
    $pipConfigHint = ""
    $pipRedirectLines = @($pipConfigLines | Where-Object { "$_" -match '(^|\.)(target|prefix|root)\s*=' })
    if ($pipRedirectLines.Count -gt 0) {
        $pipRedirectShown = @($pipRedirectLines | ForEach-Object { (("$_" -replace "`t", ' ' -replace '[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', '' -replace '[`r`n]', ' ' -replace '://\S*@([^\s/]*)', '://***@$1') -replace '([?#])\S*', '$1***' -replace '(?i)\b(Bearer|Basic)\s+\S+', '$1 ***' -replace '(?i)(cookies?\s*:\s*).*', '$1***' -replace '(?i)((?:[\w-]*?(?:token|password|passwd|secret)[\w-]*)\s*[:=]\s*")[^"]*"', '$1***"' -replace '(?i)([\w-]*?(?:token|password|passwd|secret)[\w-]*|pwd|apikey|private[_-]?key|auth|credentials?|cookies?|session(?:id)?|response)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '(?i)(authorization|x-api-key|api[-_]key)(["'']?\s*[:=]\s*["'']?|\s+)\S+', '$1$2***' -replace '([^:/])/tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]*[_-]tok[^\s/]*', '$1/***' -replace '([^:/])/[^\s/]{8,}', '$1/***' -replace '[^\s/:][^\s:]*:[^\s@/][^\s@]*@([^\s/]*)', '***@$1') })
        $pipConfigHint = " Likely cause: your pip config sets target/prefix/root ($($pipRedirectShown -join '; ')), so pip installed ReelForge into that location instead of $scripts. Remove/adjust that target/prefix/root in your pip config (pip config list) and rerun the installer."
    } elseif ($pipConfigLines.Count -gt 0) {
        $pipConfigHint = " Note: pip config settings were reported above; check them for a target/prefix/root entry (pip config list), which would make pip install into that location instead of $scripts, before blaming PATH shadowing."
    }
    $expectedExe = Join-Path $scripts "reelforge.exe"
    if ($scriptsPathPersistable) {
        $resolvedCmd = Get-Command reelforge -ErrorAction SilentlyContinue
        if (-not $resolvedCmd) {
            throw "reelforge was installed to $scripts but does not resolve on PATH.$pipConfigHint Open a new PowerShell and run: reelforge doctor"
        }
        if ((& $normSeg $resolvedCmd.Source) -ne (& $normSeg $expectedExe)) {
            throw "reelforge resolves to $($resolvedCmd.Source), not the just-installed $expectedExe - an older install may be shadowing it on PATH.$pipConfigHint Remove/reorder that entry, open a new PowerShell, and rerun the installer."
        }
    }
    $installedVersion = (& $expectedExe --version)
    Assert-LastExit "reelforge --version"
    $installedVersion = "$installedVersion".Trim()
    if ($installedVersion -ne "6.4.67") {
        Write-Host "WARNING: reelforge --version reports $installedVersion, not the plugin pin 6.4.67 (CLI/plugin skew)." -ForegroundColor Yellow
        $incomplete += "CLI version $installedVersion != plugin pin 6.4.67; rerun the installer once 6.4.67 is on PyPI so CLI and plugin match."
    } else {
        Write-Host "Verified: $expectedExe (reelforge --version = 6.4.67)." -ForegroundColor Green
    }
    # Capture the doctor exit instead of throwing on it: the plugin/MCP
    # instructions below and the INCOMPLETE summary must still print.
    $doctorExit = 0
    try { & $expectedExe doctor; $doctorExit = $LASTEXITCODE } catch { $doctorExit = 1 }
    if ($doctorExit -ne 0) {
        Write-Host "WARNING: reelforge doctor failed (exit $doctorExit); see its output above." -ForegroundColor Yellow
        $incomplete += "reelforge doctor failed (exit $doctorExit): if it reports missing FFmpeg encoders/filters (libx264/libass etc.), your FFmpeg build is too lean - install a full build (winget install Gyan.FFmpeg) and make sure it precedes the lean one on PATH; then rerun 'reelforge doctor'."
    }
    Write-Host "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)." -ForegroundColor Yellow
    Write-Host "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code" -ForegroundColor Yellow
    Write-Host "then:                 /plugin install reelforge-claude-code@reelforge" -ForegroundColor Yellow
    Write-Host "(Plugin commands are namespaced: /reelforge-claude-code:doctor, /reelforge-claude-code:onboard.)" -ForegroundColor Yellow
    Write-Host "Codex Desktop (no plugin): in your own project, register the MCP server globally with the command below." -ForegroundColor Yellow
    Write-Host "Paste these MCP registration commands in PowerShell (not cmd.exe or Git Bash): the single-quoted path is PowerShell quoting, and a `$ or backtick in the path would expand inside double quotes." -ForegroundColor Yellow
    $expectedSq = "'" + $expectedExe.Replace("'", "''") + "'"
    Write-Host "  codex mcp add reelforge -- $expectedSq mcp" -ForegroundColor Yellow
    Write-Host "(Absolute path on purpose: the MCP server otherwise calls plain 'reelforge' from the app's PATH, which a GUI-launched app may not inherit from your shell.)" -ForegroundColor Yellow
    Write-Host "and copy AGENTS.md and CLAUDE.md from the repo clone into your project (or open the clone itself, where .codex/config.toml registers it once the project is trusted in Codex)." -ForegroundColor Yellow
    Write-Host "Claude Code MCP (absolute path, global):  claude mcp add --scope user reelforge -- $expectedSq mcp" -ForegroundColor Yellow
    Write-Host "(--scope user = global; without it the registration is local to one project. Note: inside a repo clone, the project .mcp.json / .codex/config.toml (plain 'reelforge') shadows this global absolute-path registration.)" -ForegroundColor Yellow
    Write-Host "Note: the plugin ships its own .mcp.json server (plain 'reelforge'); dedup is by command, not name, so both can connect (9 tools twice). If /mcp shows duplicates, disable the plugin server there and keep this absolute-path registration." -ForegroundColor Yellow
    Write-Host "IMPORTANT: if Claude Code Desktop / Codex Desktop is already open, close and REOPEN it now: an already-open app does not inherit the new user PATH, so plain 'reelforge' (plugin commands and the .mcp.json MCP server) will not resolve inside it until it is reopened." -ForegroundColor Yellow
    Write-Host "Then open Claude Code Desktop or Codex Desktop in your project folder and choose mode 1, 2 or 3." -ForegroundColor Green
    if ($incomplete.Count -gt 0) {
        Write-Host "`nINCOMPLETE INSTALL - these items still need attention (if doctor failed above, the CLI is NOT fully working yet):" -ForegroundColor Yellow
        foreach ($item in $incomplete) { Write-Host "  - $item" -ForegroundColor Yellow }
        # Under the documented `irm ... | iex` flow this script runs in the
        # user's session: `exit` would close their terminal before they
        # can read the summary above. Only exit when run as a file.
        if ($PSCommandPath) { exit 2 }
        $global:LASTEXITCODE = 2
        return
    }
    } finally {
        Restore-InstallerPipEnv $__reelforgeSavedPipEnv
    }
    } finally {
        # Restore the original session PATH (see save at the top),
        # keeping only the promised scripts-dir prepend, deduped.
        if ($__reelforgeSessionPrepend) {
            $normPrepend = { param($e) $e.Trim().TrimEnd("\").ToLower() }
            $restPrevPath = @()
            if ($__reelforgePrevPath) {
                $restPrevPath = @($__reelforgePrevPath -split ";" |
                    Where-Object { (& $normPrepend $_) -ne (& $normPrepend $__reelforgeSessionPrepend) })
            }
            $env:Path = (@($__reelforgeSessionPrepend) + $restPrevPath) -join ";"
        } elseif ($__reelforgePrevPathSet) {
            $env:Path = $__reelforgePrevPath
        } else {
            Remove-Item Env:Path -ErrorAction SilentlyContinue
        }
        $ErrorActionPreference = $__reelforgePrevEAP
    }
}
try {
    & $__reelforgeInstaller
} finally {
    Remove-Variable __reelforgeInstaller -ErrorAction SilentlyContinue
}
