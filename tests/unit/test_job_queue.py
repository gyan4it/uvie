from uvie.application.job_queue import JobQueue, JobStore


def test_create_and_run_job(tmp_path) -> None:
    store = JobStore(tmp_path / "jobs")
    queue = JobQueue(store, max_workers=1)
    manifest = queue.create_job("fp1", {"task": "x"}, page_count=3)
    assert manifest.status == "pending"

    def process_page(idx, m):
        return f"out_{idx}"

    result = queue.run(manifest.job_id, process_page)
    assert result.status == "completed"
    assert result.completed_pages == [0, 1, 2]
    assert result.failed_pages == []
    assert len(result.output_paths) == 3


def test_resume_skips_completed(tmp_path) -> None:
    store = JobStore(tmp_path / "jobs")
    queue = JobQueue(store, max_workers=1)
    manifest = queue.create_job("fp2", page_count=3)
    calls: list[int] = []

    def process_page(idx, m):
        calls.append(idx)
        return None

    # First run: complete page 0 only by cancelling after it.
    def proc0(idx, m):
        calls.append(idx)
        if idx == 0:
            queue.cancel(manifest.job_id)
        return None

    queue.run(manifest.job_id, proc0)
    # Reset cancellation for resume
    queue._cancelled.discard(manifest.job_id)
    manifest2 = queue.resume(manifest.job_id, process_page)
    assert 0 not in calls[1:]  # page 0 not reprocessed
    assert manifest2.completed_pages == [0, 1, 2]


def test_failed_page_recorded(tmp_path) -> None:
    store = JobStore(tmp_path / "jobs")
    queue = JobQueue(store, max_workers=1)
    manifest = queue.create_job("fp3", page_count=2)

    def process_page(idx, m):
        if idx == 1:
            raise RuntimeError("boom")
        return None

    result = queue.run(manifest.job_id, process_page)
    assert result.status == "failed"
    assert result.failed_pages == [1]
    assert any("boom" in e for e in result.errors)


def test_cancel_job(tmp_path) -> None:
    store = JobStore(tmp_path / "jobs")
    queue = JobQueue(store, max_workers=1)
    manifest = queue.create_job("fp4", page_count=5)

    def process_page(idx, m):
        if idx == 2:
            queue.cancel(manifest.job_id)
        return None

    result = queue.run(manifest.job_id, process_page)
    assert result.status == "cancelled"
    assert 2 in result.completed_pages
