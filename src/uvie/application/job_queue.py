"""Job queue, manifest persistence, and resumable batch processing."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass
class JobManifest:
    job_id: str
    input_fingerprint: str
    task_config: dict[str, Any]
    page_count: int
    completed_pages: list[int] = field(default_factory=list)
    failed_pages: list[int] = field(default_factory=list)
    skipped_pages: list[int] = field(default_factory=list)
    stage_status: dict[str, str] = field(default_factory=dict)
    attempts: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    output_paths: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    status: str = "pending"


class JobStore:
    """Persist job manifests as JSON files."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, job_id: str) -> Path:
        return self.base_dir / f"{job_id}.json"

    def save(self, manifest: JobManifest) -> None:
        manifest.updated_at = datetime.now(UTC).isoformat()
        self._path(manifest.job_id).write_text(
            json.dumps(asdict(manifest), indent=2, default=str), encoding="utf-8"
        )

    def load(self, job_id: str) -> JobManifest | None:
        path = self._path(job_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return JobManifest(**data)

    def list_jobs(self) -> list[str]:
        return sorted(p.stem for p in self.base_dir.glob("*.json"))

    def delete(self, job_id: str) -> bool:
        path = self._path(job_id)
        if path.exists():
            path.unlink()
            return True
        return False


class JobQueue:
    """Simple resumable job queue with conservative concurrency."""

    def __init__(self, store: JobStore, max_workers: int = 1) -> None:
        self.store = store
        self.max_workers = max(1, max_workers)
        self._cancelled: set[str] = set()

    def create_job(
        self,
        input_fingerprint: str,
        task_config: dict[str, Any] | None = None,
        page_count: int = 0,
    ) -> JobManifest:
        manifest = JobManifest(
            job_id=uuid.uuid4().hex,
            input_fingerprint=input_fingerprint,
            task_config=task_config or {},
            page_count=page_count,
        )
        self.store.save(manifest)
        return manifest

    def cancel(self, job_id: str) -> None:
        self._cancelled.add(job_id)

    def run(
        self,
        job_id: str,
        process_page: Callable[[int, JobManifest], Any],
    ) -> JobManifest:
        manifest = self.store.load(job_id)
        if manifest is None:
            raise ValueError(f"Unknown job: {job_id}")
        if manifest.status == "completed":
            return manifest
        # Allow resuming cancelled/failed/pending jobs.
        if manifest.status in ("cancelled", "failed"):
            manifest.status = "pending"

        manifest.status = "running"
        manifest.attempts += 1
        self.store.save(manifest)

        completed = set(manifest.completed_pages)
        for page_index in range(manifest.page_count):
            if job_id in self._cancelled:
                manifest.status = "cancelled"
                self.store.save(manifest)
                return manifest
            if page_index in completed:
                continue
            try:
                result = process_page(page_index, manifest)
                if result is not None:
                    manifest.output_paths.append(str(result))
                manifest.completed_pages.append(page_index)
                completed.add(page_index)
                manifest.stage_status[f"page_{page_index}"] = "completed"
            except Exception as exc:  # noqa: BLE001 - record page failure
                manifest.failed_pages.append(page_index)
                manifest.errors.append(f"page {page_index}: {exc}")
                manifest.stage_status[f"page_{page_index}"] = "failed"
            self.store.save(manifest)

        if manifest.failed_pages:
            manifest.status = "failed"
        else:
            manifest.status = "completed"
        self.store.save(manifest)
        return manifest

    def resume(self, job_id: str, process_page: Callable[[int, JobManifest], Any]) -> JobManifest:
        return self.run(job_id, process_page)
