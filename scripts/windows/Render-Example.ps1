<#
.SYNOPSIS
  End-to-end smoke test: synthesize a clip, plan cuts, caption, render.

.DESCRIPTION
  Uses the bundled example transcript and an FFmpeg-generated test video,
  so it works on a fresh Windows machine with no camera footage. The
  output lands in output\example-final.mp4.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE); see the output above." }
}
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Push-Location $RepoRoot
try {
    $reelforge = if (Test-Path ".venv\Scripts\reelforge.exe") {
        ".venv\Scripts\reelforge.exe"
    } else {
        "reelforge"
    }

    # Validate by execution, not existence: a broken shim must fail here.
    $ffmpegOk = $false; $ffprobeOk = $false
    if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
        ffmpeg -version *> $null; $ffmpegOk = ($LASTEXITCODE -eq 0)
    }
    if (Get-Command ffprobe -ErrorAction SilentlyContinue) {
        ffprobe -version *> $null; $ffprobeOk = ($LASTEXITCODE -eq 0)
    }
    if (-not $ffmpegOk -or -not $ffprobeOk) {
        throw "ffmpeg/ffprobe not found or not runnable: run scripts\windows\Setup-ReelForge.ps1 -Install first, then reopen PowerShell."
    }
    if ($reelforge -eq "reelforge" -and -not (Get-Command reelforge -ErrorAction SilentlyContinue)) {
        throw "reelforge not found: run scripts\windows\Setup-ReelForge.ps1 -Install first, then reopen PowerShell."
    }
    New-Item -ItemType Directory -Force input, work, output | Out-Null

    if (-not (Test-Path "input\example.mp4") -or (Get-Item "input\example.mp4").Length -lt 10000) {
        ffmpeg -hide_banner -y `
            -f lavfi -i "testsrc2=size=720x1280:rate=30:duration=8" `
            -f lavfi -i "sine=frequency=220:duration=8" `
            -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest `
            "input\example.mp4"
        Assert-LastExit "ffmpeg example clip"
    }

    & $reelforge probe "input\example.mp4"
    Assert-LastExit "reelforge probe"
    & $reelforge plan "examples\transcript.json" --source "input\example.mp4" -o "work\example-edl.json"
    Assert-LastExit "reelforge plan"
    & $reelforge captions "examples\transcript.json" --edl "work\example-edl.json" `
        --preset reels --style cinematic-gold -o "work\example-captions.ass"
    Assert-LastExit "reelforge captions"
    & $reelforge render "input\example.mp4" "output\example-final.mp4" `
        --preset reels --edl "work\example-edl.json" --captions "work\example-captions.ass" `
        --progress-bar
    Assert-LastExit "reelforge render"
    if (-not (Test-Path "output\example-final.mp4") -or
        (Get-Item "output\example-final.mp4").Length -le 0) {
        throw "Render reported success but output\example-final.mp4 was not created (or is empty)."
    }

    Write-Host "`nExample render ready: output\example-final.mp4"
} finally {
    Pop-Location
}
