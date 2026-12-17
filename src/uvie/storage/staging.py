"""Automatic staging for authorized inputs outside the processing root."""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class StagedInput:
    job_id: str
    original_path: str
    staged_path: str
    metadata: dict[str, Any]


class StagingManager:
    """Stage authorized inputs into a managed staging root."""

    def __init__(self, staging_root: str | Path, cleanup: bool = True) -> None:
        self.staging_root = Path(staging_root)
        self.cleanup = cleanup
        self.staging_root.mkdir(parents=True, exist_ok=True)

    def stage(self, source_path: str | Path) -> StagedInput:
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"Source not found: {src}")
        if not src.is_file():
            raise ValueError(f"Source is not a file: {src}")

        job_id = uuid.uuid4().hex
        job_dir = self.staging_root / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        dest = job_dir / src.name
        shutil.copy2(src, dest)

        metadata = {
            "size_bytes": src.stat().st_size,
            "suffix": src.suffix,
        }
        staged = StagedInput(
            job_id=job_id,
            original_path=str(src.resolve()),
            staged_path=str(dest.resolve()),
            metadata=metadata,
        )
        (job_dir / "provenance.json").write_text(
            json.dumps(asdict(staged), indent=2), encoding="utf-8"
        )
        return staged

    def cleanup_job(self, job_id: str) -> bool:
        if not self.cleanup:
            return False
        job_dir = self.staging_root / job_id
        if job_dir.exists():
            shutil.rmtree(job_dir, ignore_errors=True)
            return True
        return False
