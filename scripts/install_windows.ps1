# Install UVIE into a local virtual environment for the portable package.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$appDir = Join-Path $root "app"
$runtimeDir = Join-Path $root "runtime"
$venvDir = Join-Path $runtimeDir ".venv"

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw "Python 3.11 or 3.12 is required and was not found on PATH."
}
$version = & python --version
if ($version -notmatch "Python 3\.(11|12)\.") {
    throw "Unsupported Python version: $version. Use Python 3.11 or 3.12."
}

New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null
if (-not (Test-Path $venvDir)) {
    python -m venv $venvDir
}
$pythonExe = Join-Path $venvDir "Scripts\python.exe"
& $pythonExe -m pip install --upgrade pip
& $pythonExe -m pip install -r (Join-Path $appDir "requirements.lock")
& $pythonExe -m pip install -e $appDir
& $pythonExe -m pip check
Write-Host "UVIE runtime installation complete."
Write-Host "For development tools, run: $pythonExe -m pip install -r (Join-Path $appDir '..\requirements-dev.lock')"
