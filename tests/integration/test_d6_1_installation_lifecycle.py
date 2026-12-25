"""D6.1 installation lifecycle tests."""

from __future__ import annotations

import os
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any

import pytest

from uvie.cli import main

POWERSHELL = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"


def test_cli_version_reports_installed_version(capsys: Any) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert output.startswith("uvie ")
    assert output.strip() != "uvie"


def test_uninstall_dry_run_preserves_files(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    (package / "app" / "marker.txt").write_text("keep", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    env = os.environ.copy()
    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(target_script),
            "-DryRun",
            "-Force",
        ],
        cwd=str(package),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert (package / "app" / "marker.txt").exists()
    assert "DRY RUN" in result.stdout


def test_uninstall_rejects_protected_root() -> None:
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-InstallRoot",
            "C:\\",
            "-DryRun",
            "-Force",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0


def test_uninstall_backup_creates_verified_archive(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    (package / "app" / "marker.txt").write_text("keep", encoding="utf-8")
    (package / "app" / ".env").write_text("secret=value", encoding="utf-8")
    (package / "user-data").mkdir()
    (package / "user-data" / "sample.txt").write_text("user data", encoding="utf-8")
    (package / "logs").mkdir()
    (package / "logs" / "app.log").write_text("log", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(target_script),
            "-Force",
            "-Backup",
        ],
        cwd=str(package),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert not (package / "app").exists()
    assert (package / "user-data" / "sample.txt").exists()
    assert (package / "logs" / "app.log").exists()
    assert (package / ".env.preserved").read_text(encoding="utf-8") == "secret=value"

    backups = list((package / "backups").glob("app-backup-*.zip"))
    assert len(backups) == 1
    with zipfile.ZipFile(backups[0]) as archive:
        names = archive.namelist()
        assert "app/marker.txt" in names
        assert "app/.env" not in names
        assert archive.testzip() is None
        assert archive.read("app/marker.txt") == b"keep"


def test_uninstall_backup_failure_prevents_deletion(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    (package / "app" / "marker.txt").write_text("keep", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    blocker = package / "backup-blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    backup_path = blocker / "backup.zip"

    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(target_script),
            "-Force",
            "-Backup",
            "-BackupPath",
            str(backup_path),
        ],
        cwd=str(package),
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert (package / "app" / "marker.txt").exists()
    assert "Backup failed" in result.stderr or "Backup failed" in result.stdout


def test_uninstall_requires_confirmation(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    (package / "app" / "marker.txt").write_text("keep", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    result = subprocess.run(  # noqa: S603
        [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(target_script)],
        cwd=str(package),
        input="NO\n",
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert (package / "app" / "marker.txt").exists()


def test_uninstall_unicode_path_dry_run(tmp_path: Path) -> None:
    package = tmp_path / "café-package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(target_script),
            "-DryRun",
            "-Force",
        ],
        cwd=str(package),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "DRY RUN" in result.stdout


def test_uninstall_rejects_junction_root(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "linked-install"
    subprocess.run(
        ["cmd.exe", "/c", "mklink", "/J", str(link), str(target)],
        check=True,
        capture_output=True,
        text=True,
    )
    (link / "app").mkdir()
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-InstallRoot",
            str(link),
            "-DryRun",
            "-Force",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "reparse point" in (result.stdout + result.stderr).lower()


def test_uninstall_rejects_path_traversal(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-InstallRoot",
            r"C:\Users\..\Windows",
            "-DryRun",
            "-Force",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0


def test_uninstall_explicit_user_data_deletion(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    (package / "user-data").mkdir()
    (package / "user-data" / "sample.txt").write_text("data", encoding="utf-8")
    (package / "logs").mkdir()
    (package / "logs" / "app.log").write_text("log", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(target_script),
            "-Force",
            "-RemoveUserData",
        ],
        cwd=str(package),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert not (package / "user-data").exists()
    assert not (package / "logs").exists()


def test_uninstall_process_detection_aborts_without_force(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    process = subprocess.Popen(
        [
            POWERSHELL,
            "-NoProfile",
            "-Command",
            f"Write-Output '{package}'; Start-Sleep -Seconds 10",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        result = subprocess.run(  # noqa: S603
            [
                POWERSHELL,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(target_script),
                "-DryRun",
            ],
            cwd=str(package),
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode != 0
        assert "Processes referencing" in result.stdout or "Processes referencing" in result.stderr
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_reinstallation_after_backup_restore(tmp_path: Path) -> None:
    package = tmp_path / "package"
    (package / "app").mkdir(parents=True)
    (package / "scripts").mkdir(parents=True)
    (package / "app" / "marker.txt").write_text("original", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "uninstall_windows.ps1"
    target_script = package / "scripts" / "uninstall_windows.ps1"
    target_script.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")

    backup = package / "backups" / "app-backup-test.zip"
    result = subprocess.run(  # noqa: S603
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(target_script),
            "-Force",
            "-Backup",
            "-BackupPath",
            str(backup),
        ],
        cwd=str(package),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert not (package / "app").exists()
    assert backup.exists()

    import zipfile

    with zipfile.ZipFile(backup) as archive:
        archive.extractall(package / "restored-app")
    restored_app = package / "restored-app" / "app"
    assert (restored_app / "marker.txt").read_text(encoding="utf-8") == "original"
    (package / "app").mkdir()
    for item in restored_app.iterdir():
        if item.is_dir():
            shutil.copytree(item, package / "app" / item.name)
        else:
            shutil.copy2(item, package / "app" / item.name)
    assert (package / "app" / "marker.txt").read_text(encoding="utf-8") == "original"
