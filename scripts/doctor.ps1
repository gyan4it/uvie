$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$venvDir = Join-Path $root "runtime\.venv"
$uvieExe = Join-Path $venvDir "Scripts\uvie.exe"
if (-not (Test-Path $uvieExe)) {
    throw "UVIE is not installed. Run scripts\install_windows.ps1 first."
}
& $uvieExe doctor @args
