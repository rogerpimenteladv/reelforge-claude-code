<#
.SYNOPSIS
  End-to-end smoke test: synthesize a clip, plan cuts, caption, render.

.DESCRIPTION
  Uses the bundled example transcript and an FFmpeg-generated test video,
  so it works on a fresh Windows machine with no camera footage. The
  output lands in output\example-final.mp4.

.EXAMPLE
  powershell -NoProfile -NonInteractive -File scripts\windows\Render-Example.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE); see the output above." }
}
# Resolve a symlinked invocation before deriving the root: a link
# or stray copy outside the clone would read another tree's
# pyproject.toml (or die with a raw Get-Content error).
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
        throw "render-example: too many symlink hops (>40) resolving '$PSCommandPath' - symlink loop? Fix the link chain and rerun."
    }
    $scriptDir = Split-Path -Parent $scriptPath
} else {
    $scriptDir = $PSScriptRoot
}
$RepoRoot = Resolve-Path -LiteralPath (Join-Path $scriptDir "..\..")
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "pyproject.toml")) -or
    -not (Test-Path -LiteralPath (Join-Path $RepoRoot "examples\transcript.json"))) {
    throw "render-example: pyproject.toml/examples not found under $RepoRoot - run it from a ReelForge clone (scripts\windows\Render-Example.ps1), not via a stray copy or broken symlink."
}
# Installer parity: drop relative/empty PATH entries before the
# ffmpeg/ffprobe/reelforge probes (a planted ffmpeg.exe in the cwd
# would run before validation), clear PYTHONHOME/PYTHONPATH and
# set PYTHONSAFEPATH=1 for the reelforge entry point. Saved values
# are restored in the finally below (dot-source safe).
$__rfPrevEnv = @{}
foreach ($__rfName in @("Path", "FFREPORT", "PYTHONHOME", "PYTHONPATH", "PYTHONSAFEPATH", "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE", "PYTHONDEBUG", "PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC", "PYTHONWARNINGS", "PY_PYTHON", "PY_PYTHON3", "PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT", "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONCOERCECLOCALE")) {
    $__rfPrevEnv[$__rfName] = if (Test-Path "Env:$__rfName") {
        (Get-Item "Env:$__rfName").Value
    } else { $null }
}
$env:Path = (@("$env:Path" -split ";" | Where-Object {
    $e = $_.Trim().Trim('"')
    $expanded = [System.Environment]::ExpandEnvironmentVariables($e)
    $expanded -match '^[A-Za-z]:[\\/]'
}) -join ";")
foreach ($__rfName in @("PYTHONHOME", "PYTHONPATH", "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE", "PYTHONDEBUG", "PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC", "PYTHONWARNINGS", "PY_PYTHON", "PY_PYTHON3", "PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT", "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONCOERCECLOCALE")) {
    Remove-Item "Env:$__rfName" -ErrorAction SilentlyContinue
}
$env:PYTHONSAFEPATH = "1"
# FFREPORT=file=<path> makes every ffmpeg run truncate that path;
# removed for this run only, restored in the finally below
# (dot-source safe, like the rest of the saved environment).
Remove-Item Env:FFREPORT -ErrorAction SilentlyContinue
$__rfPushed = $false
try {
    Push-Location -LiteralPath $RepoRoot
    $__rfPushed = $true
    $reelforge = if (Test-Path -LiteralPath ".venv\Scripts\reelforge.exe") {
        ".venv\Scripts\reelforge.exe"
    } else {
        "reelforge"
    }

    # Validate by execution, not existence: a broken shim must fail here.
    $ffmpegOk = $false; $ffprobeOk = $false
    # PS 5.1 + Stop turns a broken shim's stderr into a terminating
    # NativeCommandError; probe under Continue + try/catch instead.
    $prevEAP = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $ffmpegCmd = Get-Command ffmpeg -CommandType Application -ErrorAction SilentlyContinue
        if ($ffmpegCmd) {
            try { & $ffmpegCmd.Source -version *> $null; $ffmpegOk = ($LASTEXITCODE -eq 0) } catch { $ffmpegOk = $false }
        }
        $ffprobeCmd = Get-Command ffprobe -CommandType Application -ErrorAction SilentlyContinue
        if ($ffprobeCmd) {
            try { & $ffprobeCmd.Source -version *> $null; $ffprobeOk = ($LASTEXITCODE -eq 0) } catch { $ffprobeOk = $false }
        }
    } finally { $ErrorActionPreference = $prevEAP }
    if (-not $ffmpegOk -or -not $ffprobeOk) {
        throw "ffmpeg/ffprobe not found or not runnable: run scripts\windows\Setup-ReelForge.ps1 -Install first, then reopen PowerShell."
    }
    # Probe by execution: a broken .venv/PATH shim passes existence
    # checks but must fail here, before any render step.
    $reelforgeOk = $false
    $prevEAP = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        try { & $reelforge --version *> $null; $reelforgeOk = ($LASTEXITCODE -eq 0) } catch { $reelforgeOk = $false }
    } finally { $ErrorActionPreference = $prevEAP }
    if (-not $reelforgeOk) {
        throw "reelforge not found or not runnable ('$reelforge --version' failed): run scripts\windows\Setup-ReelForge.ps1 -Install first, then reopen PowerShell."
    }
    # A stale .venv must not smoke-test old code as if it were this clone.
    $cloneVersion = $null
    foreach ($line in Get-Content -LiteralPath "pyproject.toml") {
        if ($line -match '^version\s*=\s*"([^"]+)"') { $cloneVersion = $Matches[1]; break }
    }
    if (-not $cloneVersion) {
        throw "render-example: could not parse version from pyproject.toml; refusing to smoke-test without the version-skew guard."
    }
    $rfVersion = ("$(& $reelforge --version)").Trim()
    if ($rfVersion -ne $cloneVersion) {
        if ($reelforge -eq ".venv\Scripts\reelforge.exe") {
            throw "reelforge version skew: '$reelforge' reports $rfVersion but this clone is $cloneVersion. Reinstall into that venv (activate it, then Setup-ReelForge.ps1 -Install) so the smoke tests this code."
        }
        throw "reelforge version skew: '$reelforge' (from PATH) reports $rfVersion but this clone is $cloneVersion. Reinstall it (Setup-ReelForge.ps1 -Install) so the smoke tests this code."
    }
    # A junction/symlink parent dir would make every write below
    # land in the link target: remove the link itself (never its
    # target) before creating the dirs, like the output files.
    foreach ($smokeDir in @("input", "work", "output")) {
        if (Test-Path -LiteralPath $smokeDir) {
            $dirItem = Get-Item -LiteralPath $smokeDir -Force
            if ($dirItem.LinkType -or ($dirItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
                Write-Host "WARNING: $smokeDir is a link ($($dirItem.LinkType)); removing the link (not its target) before the smoke render."
                Remove-Item -LiteralPath $smokeDir -Force
            } elseif (-not $dirItem.PSIsContainer) {
                # A regular file named input/work/output: New-Item
                # would die with a raw error; name it instead and
                # never delete the user's file.
                throw "render-example: '$smokeDir' exists but is not a directory (regular file). Rename/remove it yourself, then rerun; nothing was overwritten."
            }
        }
    }
    New-Item -ItemType Directory -Force input, work, output | Out-Null
    # A symlinked/junction smoke output would make ffmpeg -y / the
    # render truncate the LINK TARGET: remove the link itself (never
    # its target) before writing any of them.
    if (Test-Path -LiteralPath "output\example-final.mp4") {
        Write-Host "WARNING: output\example-final.mp4 already exists and will be overwritten by this smoke render." -ForegroundColor Yellow
    }
    foreach ($smokeOut in @("work\example.mp4", "work\example-edl.json", "work\example-captions.ass", "output\example-final.mp4")) {
        if (Test-Path -LiteralPath $smokeOut) {
            $smokeItem = Get-Item -LiteralPath $smokeOut -Force
            if ($smokeItem.LinkType -or ($smokeItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
                Write-Host "WARNING: $smokeOut is a link ($($smokeItem.LinkType)); removing the link (not its target) before the smoke render."
                Remove-Item -LiteralPath $smokeOut -Force
            } elseif ($smokeItem.PSIsContainer) {
                # A directory with the smoke output name: ffmpeg/
                # render would die with a raw error. Name it and
                # never delete the user's directory.
                throw "render-example: '$smokeOut' exists but is not a regular file (directory). Rename/remove it yourself, then rerun; nothing was overwritten."
            } elseif (-not $smokeItem.PSIsContainer) {
                # Hardlink: ffmpeg -y truncates the shared inode.
                # Smoke outputs regenerate fresh; removing the
                # name first is always safe -- but say so: a user
                # file with this name must not vanish silently.
                Write-Host "WARNING: $smokeOut already exists and will be removed/regenerated by this smoke render." -ForegroundColor Yellow
                Remove-Item -LiteralPath $smokeOut -Force
            }
        }
    }

    # Always synthesize fresh in work\: reusing input\example.mp4 by
    # size alone rendered a truncated clip (or the user's own file).
    & $ffmpegCmd.Source -hide_banner -y `
        -f lavfi -i "testsrc2=size=720x1280:rate=30:duration=8" `
        -f lavfi -i "sine=frequency=220:duration=8" `
        -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest `
        "work\example.mp4"
    Assert-LastExit "ffmpeg example clip"

    & $reelforge probe "work\example.mp4"
    Assert-LastExit "reelforge probe"
    & $reelforge plan "examples\transcript.json" --source "work\example.mp4" -o "work\example-edl.json"
    Assert-LastExit "reelforge plan"
    & $reelforge captions "examples\transcript.json" --edl "work\example-edl.json" `
        --preset reels --style cinematic-gold -o "work\example-captions.ass"
    Assert-LastExit "reelforge captions"
    & $reelforge render "work\example.mp4" "output\example-final.mp4" `
        --preset reels --edl "work\example-edl.json" --captions "work\example-captions.ass" `
        --progress-bar
    Assert-LastExit "reelforge render"
    if (-not (Test-Path -LiteralPath "output\example-final.mp4") -or
        (Get-Item -LiteralPath "output\example-final.mp4").Length -le 0) {
        throw "Render reported success but output\example-final.mp4 was not created (or is empty)."
    }

    Write-Host "`nExample render ready: output\example-final.mp4"
} finally {
    foreach ($__rfName in @("Path", "FFREPORT", "PYTHONHOME", "PYTHONPATH", "PYTHONSAFEPATH", "PYTHONINSPECT", "PYTHONVERBOSE", "PYTHONPROFILEIMPORTTIME", "PYTHONOPTIMIZE", "PYTHONDEBUG", "PYTHONHASHSEED", "PYTHONIOENCODING", "PYTHONUTF8", "PYTHONMALLOC", "PYTHONWARNINGS", "PY_PYTHON", "PY_PYTHON3", "PYTHONPYCACHEPREFIX", "PYTHONDEVMODE", "PYTHONBREAKPOINT", "PYTHONLEGACYWINDOWSFSENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONCOERCECLOCALE")) {
        if ($null -eq $__rfPrevEnv[$__rfName]) {
            Remove-Item "Env:$__rfName" -ErrorAction SilentlyContinue
        } else {
            Set-Item "Env:$__rfName" $__rfPrevEnv[$__rfName]
        }
    }
    if ($__rfPushed) { Pop-Location }
}
