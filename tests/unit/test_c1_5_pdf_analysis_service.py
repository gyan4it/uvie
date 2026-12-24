"""C1.5 unit tests for PDFAnalysisService, lineage, resources and cleanup."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pymupdf
import pytest
from PIL import Image

from uvie.application.pdf_analysis_service import PdfAnalysisError, PDFAnalysisService
from uvie.domain.evidence_envelope import ProvenanceRecord
from uvie.media.pdf_ingestor import PdfIngestor


class _Perception:
    def __init__(self, *, fail: Exception | BaseException | None = None) -> None:
        self.fail = fail
        self.calls: list[dict[str, Any]] = []
        self.active = 0
        self.max_active = 0

    def __call__(self, asset: Any, question: str | None, options: Any = None, **kwargs: Any):
        self.calls.append({"asset": asset, "question": question, "kwargs": kwargs})
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            if self.fail is not None:
                raise self.fail
            return (
                {
                    "schema_version": "2.0",
                    "text_blocks": [
                        {
                            "block_id": "ocr-block-1",
                            "text": "ocr text",
                            "bbox": [1.0, 2.0, 30.0, 12.0],
                            "source": "ocr",
                            "engine": "tesseract",
                            "confidence": 0.9,
                            "status": "ocr_detected",
                        }
                    ],
                    "vlm": {
                        "policy": kwargs.get("vlm_policy", "never"),
                        "used": bool(question and kwargs.get("vlm_policy") != "never"),
                        "reason": kwargs.get("vlm_reason"),
                        "tiles": None,
                    },
                },
                None,
            )
        finally:
            self.active -= 1


def _digital_pdf(path: Path, pages: int = 1) -> Path:
    doc = pymupdf.open()
    for index in range(pages):
        page = doc.new_page(width=240, height=320)
        page.insert_text((20, 40), f"Digital page {index + 1} native text")
        page.insert_text((20, 65), "Second native line")
    doc.save(str(path))
    doc.close()
    return path


def _image_pdf(path: Path, *, pages: int = 1, mixed: bool = False) -> Path:
    image_path = path.with_suffix(".png")
    Image.new("RGB", (80, 100), (200, 30, 30)).save(image_path)
    doc = pymupdf.open()
    for index in range(pages):
        page = doc.new_page(width=240, height=320)
        if mixed:
            page.insert_text((20, 40), f"Mixed page {index + 1} native text")
        page.insert_image(page.rect, filename=str(image_path))
    doc.save(str(path))
    doc.close()
    return path


def _service(perception: _Perception | None = None, **kwargs: Any) -> PDFAnalysisService:
    kwargs.setdefault("ram_check", lambda _minimum: (True, "OK"))
    return PDFAnalysisService(perception or _Perception(), **kwargs)


def _ids(records: list[dict[str, Any]]) -> set[str]:
    return {record["evidence_id"] for record in records}


def _assert_sound_lineage(result: dict[str, Any]) -> None:
    all_records = result["evidence"]
    assert _ids(all_records) == {record["evidence_id"] for record in all_records}
    assert len(_ids(all_records)) == len(all_records)
    for record in all_records:
        UUID(record["evidence_id"])
        assert record["evidence_id"] not in record["parent_evidence_ids"]
        assert len(record["parent_evidence_ids"]) == len(set(record["parent_evidence_ids"]))
        assert record["timestamp_ms"] is None  # no fabricated PDF page time
    for validation in result["evidence_validation"]:
        assert validation["is_valid"] is True
        assert validation["is_eligible"] is True


# ---- A. Service and extraction ----------------------------------------------


def test_service_construction_and_valid_digital_pdf(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "digital.pdf", pages=2)
    service = _service()
    result = service.analyze(source, max_vlm_pages=0)

    assert result["page_count"] == 2
    assert result["processed_pages"] == 2
    assert result["overall_status"] == "completed"
    assert result["page_classifications"]["digital"] == 2
    assert result["pages"][0]["native_text"].startswith("Digital page 1")
    assert result["pages"][0]["native_text_block_count"] >= 2
    assert result["pages"][0]["width"] == 240.0
    assert result["pages"][0]["height"] == 320.0
    assert result["pages"][0]["processing_profile"] == "native_text_only"
    assert result["provenance"]["adapter"] == "PdfIngestor"
    _assert_sound_lineage(result)


def test_multipage_document_aggregation(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "multi.pdf", pages=3)
    result = _service().analyze(source, page_range="1,3", max_vlm_pages=0)

    assert result["selected_pages"] == [1, 3]
    assert [page["page_number"] for page in result["pages"]] == [1, 3]
    assert result["page_classifications"] == {
        "digital": 2,
        "scanned": 0,
        "mixed": 0,
        "uncertain": 0,
    }
    assert len(result["evidence"]) > 2
    _assert_sound_lineage(result)


def test_empty_pdf_is_explicit_not_fabricated_success(tmp_path: Path) -> None:
    source = tmp_path / "empty.pdf"
    # PyMuPDF refuses to save a new zero-page document; this minimal catalog is
    # a valid empty PDF that its repair reader accepts.
    source.write_bytes(
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
        b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
    )

    result = _service().analyze(source)

    assert result["page_count"] == 0
    assert result["processed_pages"] == 0
    assert result["pages"] == []
    assert result["overall_status"] == "completed"
    assert any("no pages" in warning for warning in result["warnings"])
    assert result["source_evidence"]["kind"] == "pdf_source"
    assert result["provenance"]["transformation_history"] == []


def test_invalid_pdf_is_classified_without_path_leak(tmp_path: Path) -> None:
    source = tmp_path / "corrupt.pdf"
    source.write_bytes(b"%PDF-1.7 invalid body")
    with pytest.raises(PdfAnalysisError) as caught:
        _service().analyze(source)
    assert caught.value.code == "PDF_PARSE_FAILED"
    assert caught.value.retryable is True
    assert str(source) not in caught.value.message
    assert "Traceback" not in caught.value.message


def test_encrypted_pdf_is_rejected_at_document_level(tmp_path: Path) -> None:
    plain = _digital_pdf(tmp_path / "plain.pdf")
    encrypted = tmp_path / "encrypted.pdf"
    doc = pymupdf.open(str(plain))
    doc.save(str(encrypted), encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    doc.close()

    with pytest.raises(PdfAnalysisError) as caught:
        _service().analyze(encrypted)
    assert caught.value.code == "PDF_PARSE_FAILED"


def test_missing_non_pdf_and_oversized_inputs(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        _service().analyze(tmp_path / "missing.pdf")

    text = tmp_path / "notes.txt"
    text.write_text("not pdf", encoding="utf-8")
    with pytest.raises(ValueError, match="Not a PDF"):
        _service().analyze(text)

    source = _digital_pdf(tmp_path / "large.pdf")
    with pytest.raises(PdfAnalysisError) as caught:
        _service(max_file_bytes=1).analyze(source)
    assert caught.value.code == "MEDIA_LIMIT_EXCEEDED"
    assert caught.value.retryable is False


class _CountingIngestor(PdfIngestor):
    def __init__(self) -> None:
        self.max_pages_seen: int | None = None

    def ingest(self, path: str, page_range: str | None = None, *, max_pages: int | None = None):
        self.max_pages_seen = max_pages
        return super().ingest(path, page_range, max_pages=max_pages)


def test_ingestion_is_bounded_and_page_limit_is_partial(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "bounded.pdf", pages=4)
    ingestor = _CountingIngestor()
    result = _service(ingestor=ingestor).analyze(source, max_pages=2, max_vlm_pages=0)

    assert ingestor.max_pages_seen == 2
    assert result["processed_pages"] == 2
    assert result["selected_pages"] == [1, 2, 3, 4]
    assert result["overall_status"] == "partial"
    assert result["resource"]["page_limit_applied"] is True
    assert any("Page limit applied" in warning for warning in result["warnings"])


def test_scanned_pdf_perception_is_sequential_and_bounded(tmp_path: Path) -> None:
    perception = _Perception()
    source = _image_pdf(tmp_path / "scanned.pdf", pages=2)
    result = _service(perception).analyze(source, max_vlm_pages=0, raster_dpi=36)

    assert len(perception.calls) == 2
    assert perception.max_active == 1
    assert result["resource"]["sequential"] is True
    assert result["resource"]["raster_dpi"] == 36
    assert result["resource"]["max_raster_pixels"] > 0
    assert result["resource"]["temp_files_created"] == 2
    assert result["resource"]["temp_files_cleaned"] == 2
    _assert_sound_lineage(result)


def test_raster_pixel_limit_preserves_other_valid_pages(tmp_path: Path) -> None:
    source = tmp_path / "mixed-types.pdf"
    image = _image_pdf(tmp_path / "scan-source.pdf")
    doc = pymupdf.open()
    page = doc.new_page(width=240, height=320)
    page.insert_text((20, 40), "Valid digital page")
    image_doc = pymupdf.open(str(image))
    doc.insert_pdf(image_doc)
    image_doc.close()
    doc.save(str(source))
    doc.close()

    result = _service(max_raster_pixels=1).analyze(source, max_vlm_pages=0)

    assert result["overall_status"] == "partial"
    assert result["pages"][0]["status"] == "completed"
    assert result["pages"][1]["status"] == "failed"
    assert "limit" in result["pages"][1]["errors"][0]
    assert result["pages"][0]["text_blocks"]


class _FailingFirstPageIngestor(PdfIngestor):
    def _ingest_page(self, doc: Any, idx: int) -> dict[str, Any]:
        if idx == 0:
            raise RuntimeError("sensitive native extraction path")
        return super()._ingest_page(doc, idx)


def test_native_extraction_failure_preserves_valid_pages(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "extract-fail.pdf", pages=2)
    result = _service(ingestor=_FailingFirstPageIngestor()).analyze(source, max_vlm_pages=0)

    assert result["overall_status"] == "partial"
    assert result["pages"][1]["status"] == "completed"
    assert result["pages"][1]["native_text"]
    assert result["pages"][0]["errors"]
    assert "sensitive" not in str(result["pages"][0]["errors"])


# ---- B/C. Evidence lineage and provenance -----------------------------------


def test_pdf_and_page_identity_are_stable_across_repeated_runs(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "stable.pdf", pages=2)
    first = _service().analyze(source, max_vlm_pages=0)
    second = _service().analyze(source, max_vlm_pages=0)

    assert first["evidence_identity"] == {"stable": True, "basis": "source_sha256"}
    assert first["source_evidence"]["evidence_id"] == second["source_evidence"]["evidence_id"]
    assert _ids(first["evidence"]) == _ids(second["evidence"])
    assert [page["evidence_id"] for page in first["pages"]] == [
        page["evidence_id"] for page in second["pages"]
    ]
    expected_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    assert first["provenance"]["source_hash"] == expected_hash


def test_unavailable_source_hash_uses_explicit_per_run_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _digital_pdf(tmp_path / "per-run.pdf")
    monkeypatch.setattr(
        "uvie.application.pdf_analysis_service.asset_source_hash", lambda _asset: None
    )
    first = _service().analyze(source, max_vlm_pages=0)
    second = _service().analyze(source, max_vlm_pages=0)

    assert first["evidence_identity"] == {"stable": False, "basis": "per_run"}
    assert first["provenance"]["source_hash"] is None
    assert first["source_evidence"]["evidence_id"] != second["source_evidence"]["evidence_id"]
    _assert_sound_lineage(first)


def test_page_and_extracted_text_parent_lineage(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "lineage.pdf")
    result = _service().analyze(source, max_vlm_pages=0)
    source_id = result["source_evidence"]["evidence_id"]
    page = result["pages"][0]

    assert page["parent_evidence_ids"] == [source_id]
    page_id = page["evidence_id"]
    native = [record for record in page["evidence"] if record["kind"] == "pdf_text"]
    assert native
    assert all(record["parent_evidence_ids"] == [page_id] for record in native)
    assert all(record["method"] == "pymupdf_native_text" for record in native)
    assert all(block["parent_evidence_ids"] == [page_id] for block in page["text_blocks"])
    assert page["evidence"][0]["coordinates"]["page_index"] == 0


def test_raster_and_ocr_derived_lineage(tmp_path: Path) -> None:
    source = _image_pdf(tmp_path / "derived.pdf")
    result = _service().analyze(source, max_vlm_pages=0, raster_dpi=36)
    page = result["pages"][0]
    page_id = page["evidence_id"]

    raster = next(record for record in page["evidence"] if record["kind"] == "page_image")
    ocr = next(record for record in page["evidence"] if record["kind"] == "ocr_text")
    assert raster["parent_evidence_ids"] == [page_id]
    assert raster["coordinates"]["space"] == "pixel"
    assert raster["coordinates"]["width"] > 0
    assert ocr["parent_evidence_ids"] == [raster["evidence_id"]]
    assert ocr["text_excerpt"] == "ocr text"


def test_provenance_has_real_adapter_duration_and_no_model_identity(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "provenance.pdf")
    result = _service().analyze(source, max_vlm_pages=0)
    provenance = result["provenance"]

    assert provenance["engine"] == "pymupdf"
    assert provenance["adapter"] == "PdfIngestor"
    assert provenance["method"] == "pdf_document_analysis"
    assert provenance["coordinate_space"] == "pdf_points"
    assert provenance["duration_ms"] >= 0
    assert provenance["model_id"] is None
    assert provenance["model_digest"] is None
    assert provenance["transformation_history"] == ["native_text_extraction"]
    assert provenance["parent_evidence_ids"] == [result["source_evidence"]["evidence_id"]]
    assert result["pages"][0]["provenance"]["duration_ms"] >= 0
    assert result["pages"][0]["provenance"]["model_id"] is None


def test_provenance_survives_typed_serialization(tmp_path: Path) -> None:
    source = _image_pdf(tmp_path / "serialize.pdf")
    result = _service().analyze(source, max_vlm_pages=0, raster_dpi=36)
    record = ProvenanceRecord.model_validate(result["provenance"])
    restored = record.to_domain_provenance()

    assert restored.engine == "pymupdf"
    assert restored.coordinate_space.value == "pdf_points"
    assert restored.source_hash == result["provenance"]["source_hash"]
    assert restored.parent_evidence_ids == result["provenance"]["parent_evidence_ids"]
    assert any(step.startswith("page_rasterization") for step in restored.transformation_history)
    json.dumps(result)


def test_partial_result_provenance_records_only_actual_work(tmp_path: Path) -> None:
    source = _image_pdf(tmp_path / "partial.pdf")
    result = _service(max_raster_pixels=1).analyze(source, max_vlm_pages=0)

    assert result["overall_status"] == "failed"
    assert result["provenance"]["transformation_history"] == ["native_text_extraction"]
    assert "page_rasterization" not in result["provenance"]["transformation_history"]
    assert result["provenance"]["model_id"] is None
    assert result["pages"][0]["status"] == "failed"


def test_vlm_transformation_recorded_only_when_really_used(tmp_path: Path) -> None:
    source = _image_pdf(tmp_path / "vlm.pdf")
    result = _service().analyze(
        source, question="Describe the page", vlm_threshold=0.0, raster_dpi=36
    )
    assert any((page.get("vlm") or {}).get("used") for page in result["pages"])
    assert "vlm_image_analysis" in result["provenance"]["transformation_history"]
    # A document-level model id is still unavailable and is never invented.
    assert result["provenance"]["model_id"] is None


# ---- D/E/F. Resources and temporary lifecycle -------------------------------


def _assert_workspace_empty(root: Path) -> None:
    assert not root.exists() or list(root.iterdir()) == []


def test_temp_cleanup_after_success_and_no_source_overwrite(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = _image_pdf(tmp_path / "cleanup.pdf")
    original = source.read_bytes()
    result = _service(temp_root=root).analyze(source, max_vlm_pages=0, raster_dpi=36)

    assert result["resource"]["temp_files_cleaned"] == result["resource"]["temp_files_created"]
    assert source.read_bytes() == original
    _assert_workspace_empty(root)
    assert not list(tmp_path.glob("page_*.png"))


def test_temp_cleanup_after_page_rendering_failure(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = _image_pdf(tmp_path / "render-fail.pdf")
    result = _service(temp_root=root, max_raster_pixels=1).analyze(source, max_vlm_pages=0)
    assert result["pages"][0]["status"] == "failed"
    _assert_workspace_empty(root)


def test_temp_cleanup_after_invalid_input(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = tmp_path / "bad.pdf"
    source.write_bytes(b"not a real pdf")
    with pytest.raises(PdfAnalysisError):
        _service(temp_root=root).analyze(source)
    _assert_workspace_empty(root)


def test_temp_cleanup_after_ram_resource_failure(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = _image_pdf(tmp_path / "ram-fail.pdf")

    def _low_ram(_minimum: int) -> tuple[bool, str]:
        return False, "CRITICAL: only 900 MB free"

    with pytest.raises(PdfAnalysisError) as caught:
        _service(temp_root=root, ram_check=_low_ram).analyze(source, raster_dpi=36)
    assert caught.value.code == "RAM_INSUFFICIENT"
    assert caught.value.retryable is True
    _assert_workspace_empty(root)


def test_temp_cleanup_after_unexpected_perception_exception(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = _image_pdf(tmp_path / "interrupt.pdf")
    with pytest.raises(KeyboardInterrupt):
        _service(_Perception(fail=KeyboardInterrupt()), temp_root=root).analyze(
            source, raster_dpi=36
        )
    _assert_workspace_empty(root)


def test_temp_workspace_failure_is_classified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _digital_pdf(tmp_path / "temp-fail.pdf")
    monkeypatch.setattr(
        "uvie.application.pdf_analysis_service.tempfile.mkdtemp",
        lambda **_kwargs: (_ for _ in ()).throw(OSError("disk full")),
    )
    with pytest.raises(PdfAnalysisError) as caught:
        _service(temp_root=tmp_path / "work").analyze(source)
    assert caught.value.code == "RESOURCE_LIMIT"
    assert "disk full" not in caught.value.message


def test_partial_deadline_result_preserves_completed_page_and_cleanup(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = _digital_pdf(tmp_path / "deadline.pdf", pages=3)
    result = _service(temp_root=root).analyze(source, total_timeout_s=0.0, max_vlm_pages=0)

    assert result["overall_status"] == "partial"
    assert result["pages"][0]["status"] == "completed"
    assert result["pages"][0]["text_blocks"]
    assert result["skipped_pages"] == [2, 3]
    assert result["resource"]["cancellation_supported"] is False
    _assert_workspace_empty(root)


def test_error_messages_do_not_expose_internal_paths(tmp_path: Path) -> None:
    source = _image_pdf(tmp_path / "safe-errors.pdf")
    result = _service(_Perception(fail=RuntimeError(str(source)))).analyze(source, raster_dpi=36)

    page = result["pages"][0]
    assert page["status"] == "failed"
    assert str(source) not in str(page["errors"])
    assert "Traceback" not in str(page["errors"])
    assert result["overall_status"] == "failed"


def test_document_evidence_is_not_duplicated_across_pages(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "dedup.pdf", pages=3)
    result = _service().analyze(source, max_vlm_pages=0)
    document_ids = _ids(result["evidence"])
    assert len(document_ids) == len(result["evidence"])
    for page in result["pages"]:
        assert _ids(page["evidence"]) <= document_ids
        assert page["evidence_id"] in document_ids
        for validation in page["evidence_validation"]:
            assert validation["is_valid"] is True
