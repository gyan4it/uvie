$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$venvDir = Join-Path $root "runtime\.venv"
$pythonExe = Join-Path $venvDir "Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    throw "UVIE is not installed. Run scripts\install_windows.ps1 first."
}
& $pythonExe -m uvie.api.server @args
