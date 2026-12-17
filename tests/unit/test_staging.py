from pathlib import Path

from uvie.storage.staging import StagingManager


def test_stage_copies_file(tmp_path: Path) -> None:
    src = tmp_path / "input.png"
    src.write_bytes(b"\x89PNG\r\n\x1a\n")
    staging_root = tmp_path / "staging"
    manager = StagingManager(staging_root, cleanup=False)
    staged = manager.stage(src)
    assert Path(staged.staged_path).exists()
    assert Path(staged.staged_path).read_bytes() == src.read_bytes()
    assert Path(staged.original_path) == src.resolve()
    assert (Path(staged.staged_path).parent / "provenance.json").exists()


def test_stage_missing_raises(tmp_path: Path) -> None:
    manager = StagingManager(tmp_path / "staging", cleanup=False)
    try:
        manager.stage(tmp_path / "nope.png")
    except FileNotFoundError:
        return
    raise AssertionError("expected FileNotFoundError")


def test_cleanup_job(tmp_path: Path) -> None:
    src = tmp_path / "input.png"
    src.write_bytes(b"\x89PNG\r\n\x1a\n")
    staging_root = tmp_path / "staging"
    manager = StagingManager(staging_root, cleanup=True)
    staged = manager.stage(src)
    job_dir = Path(staged.staged_path).parent
    assert job_dir.exists()
    assert manager.cleanup_job(staged.job_id) is True
    assert not job_dir.exists()
