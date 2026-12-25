# Safe manual uninstallation procedure for a UVIE portable distribution.
#
# Application files are removed. User configuration, user data, logs, and generated
# documents are preserved unless -RemoveUserData is explicitly given.

[CmdletBinding()]
param(
    [string]$InstallRoot = "",
    [string]$UserDataRoot = "",
    [switch]$RemoveUserData,
    [switch]$DryRun,
    [switch]$Force,
    [switch]$Backup,
    [string]$BackupPath = "",
    [switch]$IncludeEnvInBackup,
    [switch]$IncludeUserDataInBackup,
    [switch]$OverwriteBackup
)

if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Split-Path -Parent $PSScriptRoot
}

$ErrorActionPreference = "Stop"

function Resolve-FullPath([string]$PathValue) {
    return [System.IO.Path]::GetFullPath($PathValue)
}

function Test-ReparsePoint([string]$PathValue) {
    try {
        $item = Get-Item -LiteralPath $PathValue -Force -ErrorAction Stop
        return [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    } catch {
        return $false
    }
}

function Assert-SafeRoot([string]$PathValue, [string]$Label) {
    $full = Resolve-FullPath $PathValue
    if ($full.Length -lt 4 -or $full -match "^[A-Za-z]:\\?$") {
        throw "$Label is unsafe or too broad: $full"
    }
    $protected = @("C:\", "C:\Windows", "C:\Program Files", "C:\Users")
    foreach ($protectedPath in $protected) {
        if ($full -ieq $protectedPath) {
            throw "$Label points to a protected location: $full"
        }
    }
    if (Test-Path -LiteralPath $full) {
        if (Test-ReparsePoint $full) {
            throw "$Label points to a reparse point or linked directory and cannot be processed safely: $full"
        }
    }
    return $full
}

function Test-SafeChildPath([string]$PathValue, [string]$Label) {
    $full = Assert-SafeRoot $PathValue $Label
    # A child application or data path must not be the install root itself.
    if ($full -ieq $installRootFull) {
        throw "$Label must not be the installation root: $full"
    }
    return $full
}

$installRootFull = Assert-SafeRoot $InstallRoot "InstallRoot"
if (-not (Test-Path -LiteralPath $installRootFull)) {
    throw "InstallRoot does not exist: $installRootFull"
}

if ([string]::IsNullOrWhiteSpace($UserDataRoot)) {
    $userDataFull = Join-Path $installRootFull "user-data"
    $logsFull = Join-Path $installRootFull "logs"
} else {
    $userDataFull = Assert-SafeRoot $UserDataRoot "UserDataRoot"
    $logsFull = $userDataFull
}

# Application paths are fixed and never derived from user input.
$applicationPaths = @(
    (Join-Path $installRootFull "app"),
    (Join-Path $installRootFull "runtime"),
    (Join-Path $installRootFull "scripts"),
    (Join-Path $installRootFull "VERSION.txt"),
    (Join-Path $installRootFull "README-PORTABLE.txt")
)

foreach ($path in $applicationPaths) {
    if (Test-Path -LiteralPath $path) {
        if (Test-ReparsePoint $path) {
            throw "Application path points to a reparse point or linked directory and cannot be processed safely: $path"
        }
    }
}

if ($RemoveUserData) {
    foreach ($path in @($userDataFull, $logsFull)) {
        if ($path -ieq $installRootFull) {
            throw "Refusing to remove a user-data path that is the installation root: $path"
        }
        if (Test-Path -LiteralPath $path) {
            if (Test-ReparsePoint $path) {
                throw "User-data path points to a reparse point or linked directory and cannot be processed safely: $path"
            }
        }
    }
}

# Preserve .env before removing the application payload.
$envPath = Join-Path $installRootFull "app\.env"
$preservedEnv = Join-Path $installRootFull ".env.preserved"
if (Test-Path -LiteralPath $envPath) {
    if ($DryRun) {
        Write-Host "DRY RUN: would preserve $envPath to $preservedEnv"
    } else {
        Copy-Item -LiteralPath $envPath -Destination $preservedEnv -Force
        Write-Host "Preserved configuration to $preservedEnv"
    }
}

# Best-effort process check. This is advisory; it does not kill processes.
$running = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.CommandLine -and ($_.CommandLine -like "*$installRootFull*")
}
if ($running) {
    Write-Host "WARNING: Processes referencing the installation root may be running:"
    $running | ForEach-Object { Write-Host "  PID $($_.ProcessId): $($_.Name)" }
    if (-not $Force) {
        throw "Stop running UVIE processes before uninstallation, or use -Force."
    }
}

Write-Host "Uninstallation plan:"
Write-Host "  Install root: $installRootFull"
foreach ($path in $applicationPaths) {
    if (Test-Path -LiteralPath $path) {
        Write-Host "  REMOVE: $path"
    }
}
if ($Backup) {
    if ([string]::IsNullOrWhiteSpace($BackupPath)) {
        $backupDir = Join-Path $installRootFull "backups"
        New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
        $timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $BackupPath = Join-Path $backupDir "app-backup-$timestamp.zip"
    } else {
        $backupParent = Split-Path -Parent $BackupPath
        if (-not [string]::IsNullOrWhiteSpace($backupParent)) {
            New-Item -ItemType Directory -Path $backupParent -Force | Out-Null
        }
    }
    $BackupPath = Resolve-FullPath $BackupPath
    if ((Test-Path -LiteralPath $BackupPath) -and -not ($Force -or $OverwriteBackup)) {
        throw "Backup already exists and will not be overwritten: $BackupPath"
    }
    Write-Host "  BACKUP: $BackupPath"
}
if ($RemoveUserData) {
    foreach ($path in @($userDataFull, $logsFull)) {
        if (Test-Path -LiteralPath $path) {
            Write-Host "  REMOVE USER DATA: $path"
        }
    }
} else {
    Write-Host "  PRESERVE: $userDataFull"
    Write-Host "  PRESERVE: $logsFull"
    if (Test-Path -LiteralPath $preservedEnv) {
        Write-Host "  PRESERVE CONFIG BACKUP: $preservedEnv"
    }
}

if ($DryRun) {
    if ($Backup) {
        Write-Host "DRY RUN: would create backup at $BackupPath"
    }
    Write-Host "DRY RUN: no files were removed."
    exit 0
}

if ($Backup) {
    $stage = Join-Path ([System.IO.Path]::GetTempPath()) ("uvie_backup_stage_" + [System.Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $stage | Out-Null
    try {
        $stageApp = Join-Path $stage "app"
        New-Item -ItemType Directory -Path $stageApp | Out-Null
        if (Test-Path -LiteralPath (Join-Path $installRootFull "app")) {
            Get-ChildItem -LiteralPath (Join-Path $installRootFull "app") -Force | ForEach-Object {
                if ($IncludeEnvInBackup -or $_.Name -ne ".env") {
                    Copy-Item -LiteralPath $_.FullName -Destination $stageApp -Recurse -Force
                }
            }
            if (-not $IncludeEnvInBackup -and (Test-Path -LiteralPath (Join-Path $installRootFull "app\.env"))) {
                Write-Host "Backup excludes .env unless -IncludeEnvInBackup is supplied."
            }
        }
        if ($IncludeUserDataInBackup) {
            if (Test-Path -LiteralPath $userDataFull) {
                Copy-Item -LiteralPath $userDataFull -Destination (Join-Path $stage "user-data") -Recurse -Force
            }
            if (Test-Path -LiteralPath $logsFull) {
                Copy-Item -LiteralPath $logsFull -Destination (Join-Path $stage "logs") -Recurse -Force
            }
        }
        if (Test-Path -LiteralPath (Join-Path $installRootFull "VERSION.txt")) {
            Copy-Item -LiteralPath (Join-Path $installRootFull "VERSION.txt") -Destination $stage -Force
        }
        if (Test-Path -LiteralPath (Join-Path $installRootFull "README-PORTABLE.txt")) {
            Copy-Item -LiteralPath (Join-Path $installRootFull "README-PORTABLE.txt") -Destination $stage -Force
        }

        if (Test-Path -LiteralPath $BackupPath) {
            Remove-Item -LiteralPath $BackupPath -Force
        }
        Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $BackupPath -CompressionLevel Optimal

        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead($BackupPath)
        try {
            if ($zip.Entries.Count -eq 0) {
                throw "Backup archive is empty."
            }
            foreach ($entry in $zip.Entries) {
                $name = $entry.FullName
                if ($name.StartsWith("/") -or $name -match "\.\./" -or $name -match "\.\.\\") {
                    throw "Unsafe path in backup archive: $name"
                }
            }
        } finally {
            $zip.Dispose()
        }
        $size = (Get-Item -LiteralPath $BackupPath).Length
        Write-Host "Created backup: $BackupPath ($size bytes)"
    } catch {
        throw "Backup failed; uninstallation aborted: $($_.Exception.Message)"
    } finally {
        if (Test-Path -LiteralPath $stage) {
            Remove-Item -LiteralPath $stage -Recurse -Force
        }
    }
}

if (-not $Force) {
    $confirmation = Read-Host "Type REMOVE to confirm uninstallation"
    if ($confirmation -ne "REMOVE") {
        Write-Host "Uninstallation cancelled."
        exit 1
    }
}

foreach ($path in $applicationPaths) {
    if (Test-Path -LiteralPath $path) {
        Remove-Item -Recurse -Force $path
        Write-Host "Removed $path"
    }
}

if ($RemoveUserData) {
    foreach ($path in @($userDataFull, $logsFull)) {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -Recurse -Force $path
            Write-Host "Removed user data $path"
        }
    }
}

Write-Host "Uninstallation complete. User configuration and data were preserved unless -RemoveUserData was used."
exit 0
