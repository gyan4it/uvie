# UVIE Windows portable package builder.
#
# This script creates a reproducible, portable directory and zip archive from
# the current repository. It does not bundle model weights, Ollama, Tesseract,
# FFmpeg, .env files, private data, or development-only caches.

[CmdletBinding()]
param(
    [string]$Version = "2.2.2",
    [string]$OutputRoot = "dist"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$packageName = "uvie-$Version-windows-portable"
$stageRoot = Join-Path $repoRoot $OutputRoot
$stageDir = Join-Path $stageRoot $packageName
$zipPath = Join-Path $stageRoot "$packageName.zip"

if (Test-Path $stageDir) {
    Remove-Item -Recurse -Force $stageDir
}
New-Item -ItemType Directory -Path $stageDir | Out-Null

# Application payload. Keep source, configuration templates, documentation and
# lock files. Exclude repository metadata, virtual environments, caches, tests
# are retained for verification but private/generated artifacts are excluded.
$copyItems = @("src", "docs", "config.yaml", ".env.example", "requirements.lock", "requirements-dev.lock", "pyproject.toml", "README.md")
foreach ($item in $copyItems) {
    $source = Join-Path $repoRoot $item
    if (Test-Path $source) {
        $destination = Join-Path $stageDir "app\$item"
        New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
        if (Test-Path $source -PathType Container) {
            Copy-Item -Path $source -Destination $destination -Recurse -Force
        } else {
            Copy-Item -Path $source -Destination $destination -Force
        }
    }
}

# Remove generated and private artifacts that may have been copied.
$excludedNames = @(".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git", "dist", "build", "work", "tmp")
Get-ChildItem -Path (Join-Path $stageDir "app") -Recurse -Force | Where-Object {
    $excludedNames -contains $_.Name
} | ForEach-Object {
    Remove-Item -Recurse -Force $_.FullName
}
Get-ChildItem -Path (Join-Path $stageDir "app") -Recurse -Force -Include "*.pyc", "*.pyo", "*.pyd", "*.log", "*.mp4", "*.mov", "*.avi", "*.mkv", "*.png", "*.jpg", "*.jpeg", "*.webp", "*.pdf" | ForEach-Object {
    Remove-Item -Force $_.FullName
}

# Runtime scripts.
$scriptsDir = Join-Path $stageDir "scripts"
New-Item -ItemType Directory -Path $scriptsDir | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot "install_windows.ps1") -Destination (Join-Path $scriptsDir "install_windows.ps1") -Force
Copy-Item -Path (Join-Path $PSScriptRoot "run_mcp.ps1") -Destination (Join-Path $scriptsDir "run_mcp.ps1") -Force
Copy-Item -Path (Join-Path $PSScriptRoot "run_rest.ps1") -Destination (Join-Path $scriptsDir "run_rest.ps1") -Force
Copy-Item -Path (Join-Path $PSScriptRoot "doctor.ps1") -Destination (Join-Path $scriptsDir "doctor.ps1") -Force

Set-Content -Path (Join-Path $stageDir "VERSION.txt") -Value $Version -Encoding UTF8
Set-Content -Path (Join-Path $stageDir "README-PORTABLE.txt") -Value @"
UVIE $Version Windows portable distribution

1. Install Python 3.11 or 3.12.
2. Run scripts\install_windows.ps1.
3. Configure .env from app\.env.example.
4. Run scripts\doctor.ps1.
5. Run scripts\run_mcp.ps1 or scripts\run_rest.ps1.

External prerequisites: Ollama, Tesseract-OCR, and FFmpeg are optional and are not bundled.
"@ -Encoding UTF8

if (Test-Path $zipPath) {
    Remove-Item -Force $zipPath
}
Compress-Archive -Path (Join-Path $stageDir "*") -DestinationPath $zipPath -CompressionLevel Optimal
Write-Host "Created $zipPath"
Write-Host "Staged directory: $stageDir"
