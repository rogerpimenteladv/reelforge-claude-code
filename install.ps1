# ReelForge for Claude Code - Windows installer (no admin required)
$ErrorActionPreference = "Stop"
Write-Host "ReelForge installer" -ForegroundColor Yellow
foreach ($tool in @("python", "ffmpeg", "ffprobe")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Missing $tool - installing via winget..." -ForegroundColor Cyan
        if ($tool -eq "python") { winget install -e --id Python.Python.3.12 }
        else { winget install -e --id Gyan.FFmpeg }
    }
}
python -m pip install --user --upgrade reelforge-claude-code
reelforge doctor
Write-Host "Done. Open Claude Code Desktop in your project folder and ask it to edit." -ForegroundColor Green
