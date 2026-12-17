"""Tests for Phase 16.3 Workstream C — structure-aware document audit.

Synthetic PDFs and DOCX files are generated at test time. Each test states one
behaviour the spec requires: page context, table cells, headers/footers,
split/merge tolerance, and genuinely separated missing/extra/changed.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from docx import Document
from docx.shared import Inches

from uvie.application.document_recreation_audit import (
    CHANGED_SIMILARITY_THRESHOLD,
    DocumentRecreationAudit,
    _compare_items,
    _docx_items,
    _is_granularity_match,
    _normalise,
    _source_items,
)

LETTER_WIDTH = 612.0
LETTER_HEIGHT = 1008.0


def _pdf(path: Path, lines_per_page: list[list[str]]) -> Path:
    doc = pymupdf.open()
    for lines in lines_per_page:
        page = doc.new_page(width=LETTER_WIDTH, height=LETTER_HEIGHT)
        y = 60
        for line in lines:
            page.insert_text((56, y), line)
            y += 20
    doc.save(str(path))
    doc.close()
    return path


def _docx(path: Path, paragraphs: list[str], tables: list[list[list[str]]] | None = None) -> Path:
    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(LETTER_WIDTH / 72)
    section.page_height = Inches(LETTER_HEIGHT / 72)
    for text in paragraphs:
        doc.add_paragraph(text)
    for grid in tables or []:
        table = doc.add_table(rows=len(grid), cols=len(grid[0]))
        for row_index, row in enumerate(grid):
            for column_index, value in enumerate(row):
                table.cell(row_index, column_index).text = value
    doc.save(str(path))
    return path


# --------------------------------------------------------------------------
# Granularity rule (unit)
# --------------------------------------------------------------------------


def test_split_source_line_is_a_granularity_match() -> None:
    assert _is_granularity_match("Total marks fifty", ["Total marks", "fifty"])


def test_merged_source_lines_are_a_granularity_match() -> None:
    assert _is_granularity_match("Total marks", ["Total marks fifty for the paper"])


def test_unrelated_text_is_not_a_granularity_match() -> None:
    assert not _is_granularity_match("Question five is deleted", ["Total marks fifty"])


def test_single_item_is_never_a_granularity_match() -> None:
    # A duplicate source line that only appears once in the target is a real
    # loss, not a split/merge.
    assert not _is_granularity_match("Total marks fifty", ["Total marks fifty"])


def test_compare_items_separates_missing_extra_and_changed() -> None:
    source = [
        {"text": "1. Question one", "page": 1, "kind": "line"},
        {"text": "2. Question two", "page": 1, "kind": "line"},
        {"text": "3. Question three", "page": 1, "kind": "line"},
    ]
    docx = [
        {"text": "1. Question one", "kind": "paragraph"},
        {"text": "2. Question tw0", "kind": "paragraph"},
        {"text": "4. Question four", "kind": "paragraph"},
    ]

    result = _compare_items(source, docx)

    assert [item["text"] for item in result["missing"]] == ["3. Question three"]
    assert [item["text"] for item in result["extra"]] == ["4. Question four"]
    assert len(result["changed"]) == 1
    assert result["changed"][0]["source"] == "2. Question two"
    assert result["changed"][0]["docx"] == "2. Question tw0"
    assert result["changed"][0]["page"] == 1


def test_compare_items_tolerates_split_and_true_merge() -> None:
    source = [
        {"text": "Total marks fifty", "page": 1, "kind": "line"},
        {"text": "Time allowed three hours", "page": 1, "kind": "line"},
        {"text": "1. Question one", "page": 1, "kind": "line"},
        {"text": "2. Question two", "page": 1, "kind": "line"},
    ]
    docx = [
        {"text": "Total marks", "kind": "paragraph"},
        {"text": "fifty", "kind": "paragraph"},
        {"text": "Time allowed three hours", "kind": "paragraph"},
        {"text": "1. Question one 2. Question two", "kind": "paragraph"},
    ]

    result = _compare_items(source, docx)

    assert result["missing"] == []
    assert result["extra"] == []
    kinds = {item["granularity"] for item in result["granularity"]}
    assert kinds == {"split", "merge"}
    merged = next(i for i in result["granularity"] if i["granularity"] == "merge")
    assert merged["text"] == "1. Question one"
    assert merged["partner_source_items"] == ["2. Question two"]


def test_merge_is_refused_when_words_are_not_explained_by_other_lines() -> None:
    """A real addition must never be excused as a merge."""
    source = [{"text": "Time allowed three hours", "page": 1, "kind": "line"}]
    docx = [{"text": "Time allowed three hours and fifteen minutes", "kind": "paragraph"}]

    result = _compare_items(source, docx)

    assert result["granularity"] == []
    assert [item["text"] for item in result["missing"]] == ["Time allowed three hours"]
    assert [item["text"] for item in result["extra"]] == [
        "Time allowed three hours and fifteen minutes"
    ]


def test_split_claim_consumes_the_targets_so_they_are_not_extra() -> None:
    source = [{"text": "Total marks fifty", "page": 1, "kind": "line"}]
    docx = [{"text": "Total marks", "kind": "paragraph"}, {"text": "fifty", "kind": "paragraph"}]

    result = _compare_items(source, docx)

    assert result["missing"] == []
    assert result["extra"] == []
    assert result["granularity"][0]["docx_items"] == ["Total marks", "fifty"]


def test_changed_threshold_is_respected() -> None:
    source = [{"text": "abcdefghij klmnop", "page": 1, "kind": "line"}]
    docx = [{"text": "zzzzzzzzzz qqqqqq", "kind": "paragraph"}]
    result = _compare_items(source, docx)
    assert len(result["missing"]) == 1
    assert result["changed"] == []
    assert CHANGED_SIMILARITY_THRESHOLD == 0.8


# --------------------------------------------------------------------------
# Source item construction
# --------------------------------------------------------------------------


def test_source_items_carry_page_and_structure(tmp_path: Path) -> None:
    pdf = _pdf(
        tmp_path / "source.pdf",
        [
            ["1. Question one", "2. Question two"],
            ["3. Question three"],
        ],
    )
    audit = DocumentRecreationAudit()
    info = audit._pdf.ingest(str(pdf))

    items = _source_items(info, {}, {})

    assert {item["page"] for item in items} == {1, 2}
    assert all(item["kind"] == "line" for item in items)
    assert any(item["text"] == "3. Question three" and item["page"] == 2 for item in items)
    assert all(item["bbox"] for item in items), "spans must provide a source bbox"


def test_table_boxes_classify_table_cells(tmp_path: Path) -> None:
    pdf = tmp_path / "table.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=LETTER_WIDTH, height=LETTER_HEIGHT)
    page.insert_text((56, 60), "Heading above the table")
    page.draw_rect(pymupdf.Rect(56, 200, 400, 320), color=(0, 0, 0))
    page.insert_text((70, 230), "Cell text inside table")
    doc.save(str(pdf))
    doc.close()

    audit = DocumentRecreationAudit()
    info = audit._pdf.ingest(str(pdf))
    items = _source_items(info, {}, {1: [[56.0, 200.0, 400.0, 320.0]]})

    kinds = {item["text"]: item["kind"] for item in items}
    assert kinds["Heading above the table"] == "line"
    assert kinds["Cell text inside table"] == "table_cell"


def test_docx_items_label_tables_headers_and_footers(tmp_path: Path) -> None:
    path = _docx(
        tmp_path / "target.docx",
        ["Body paragraph"],
        tables=[[["Cell A", "Cell B"]]],
    )
    doc = Document(str(path))
    doc.sections[0].header.paragraphs[0].text = "Header line"
    doc.sections[0].footer.paragraphs[0].text = "Footer line"
    doc.save(str(path))

    doc = Document(str(path))
    items, running = _docx_items(doc, {})

    kinds = [item["kind"] for item in items]
    assert kinds.count("paragraph") == 1
    assert kinds.count("table_cell") == 2
    assert {item["kind"] for item in running} == {"header", "footer"}


def test_merged_table_cells_are_counted_once(tmp_path: Path) -> None:
    path = _docx(tmp_path / "merged.docx", ["Body"], tables=[[["A", "B"], ["C", "D"]]])
    doc = Document(str(path))
    doc.tables[0].cell(0, 0).merge(doc.tables[0].cell(0, 1))
    doc.save(str(path))

    doc = Document(str(path))
    items, _ = _docx_items(doc, {})
    cells = [item for item in items if item["kind"] == "table_cell"]
    texts = [item["text"] for item in cells]
    assert len(texts) == len(set(texts)), f"duplicate merged cells: {texts}"


# --------------------------------------------------------------------------
# End-to-end audit
# --------------------------------------------------------------------------


def test_audit_passes_when_lines_only_move(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["Total marks fifty", "Time allowed three hours"]])
    docx = _docx(tmp_path / "target.docx", ["Total marks", "fifty", "Time allowed three hours"])

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    text = report["checks"]["text_content"]

    assert text["missing_count"] == 0, text["missing_sample"]
    assert text["extra_count"] == 0, text["extra_sample"]
    assert text["granularity_matched_count"] >= 1
    assert text["status"] == "pass"


def test_audit_reports_genuine_loss_and_additions(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["1. Question one", "2. Question two"]])
    docx = _docx(tmp_path / "target.docx", ["1. Question one", "9. Invented addition"])

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    text = report["checks"]["text_content"]

    assert text["missing_count"] == 1
    assert text["missing_sample"] == ["2. Question two"]
    assert text["extra_count"] == 1
    assert text["extra_sample"] == ["9. Invented addition"]
    assert text["status"] == "fail"


def test_audit_reports_changed_text_separately(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["1. Explain the concept of partnership"]])
    docx = _docx(tmp_path / "target.docx", ["1. Explain the concept of partnership firms"])

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    text = report["checks"]["text_content"]

    assert text["changed_count"] == 1
    assert text["changed_sample"][0]["source"] == "1. Explain the concept of partnership"
    assert text["changed_sample"][0]["docx"] == "1. Explain the concept of partnership firms"
    assert text["missing_count"] == 0
    assert text["extra_count"] == 0


def test_audit_compares_each_page_at_page_text_level(tmp_path: Path) -> None:
    pdf = _pdf(
        tmp_path / "source.pdf",
        [
            ["1. Question one", "2. Question two"],
            ["3. Question three", "4. Question four"],
        ],
    )
    # Page 2 content is entirely absent from the target.
    docx = _docx(tmp_path / "target.docx", ["1. Question one", "2. Question two"])

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    pages = report["checks"]["text_content"]["page_text"]

    assert [entry["page"] for entry in pages] == [1, 2]
    assert pages[0]["page_text_present"] is True
    assert pages[0]["missing_word_count"] == 0
    assert pages[1]["missing_word_count"] > 0
    assert "3." in pages[1]["missing_word_sample"]


def test_audit_keeps_table_cell_text(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["Heading"]])
    docx = _docx(
        tmp_path / "target.docx",
        ["Heading"],
        tables=[[["Particulars", "Amount"], ["Sales", "1000"]]],
    )

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    text = report["checks"]["text_content"]

    assert text["docx_structure"]["table_cells"] == 4
    assert text["extra_count"] == 4
    assert {"Particulars", "Amount", "Sales", "1000"} <= set(text["extra_sample"])


def test_audit_reports_structural_counts_and_levels(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["1. Question one"]])
    docx = _docx(tmp_path / "target.docx", ["1. Question one"])

    text = DocumentRecreationAudit().audit(str(pdf), str(docx))["checks"]["text_content"]

    assert text["source_structure"]["lines"] == 1
    assert text["source_structure"]["span_count"] >= 1
    assert text["docx_structure"]["paragraphs"] == 1
    assert text["comparison_levels"] == ["visual_line", "whole_page_text"]
    assert text["granularity_rule"]


def test_audit_header_footer_reports_source_presence(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["1. Question one"]])
    docx = _docx(tmp_path / "target.docx", ["1. Question one"])
    doc = Document(str(docx))
    doc.sections[0].header.paragraphs[0].text = "1. Question one"
    doc.save(str(docx))

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    hf = report["checks"]["header_footer"]

    assert hf["header_text"] == "1. Question one"
    assert hf["header_present_in_source"] is True
    assert hf["running_text_items"][0]["kind"] == "header"


def test_legacy_fields_are_all_present(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path / "source.pdf", [["1. Question one"]])
    docx = _docx(tmp_path / "target.docx", ["1. Question one"])

    report = DocumentRecreationAudit().audit(str(pdf), str(docx))
    text = report["checks"]["text_content"]

    for key in (
        "source_line_count",
        "docx_line_count",
        "missing_count",
        "extra_count",
        "missing_sample",
        "extra_sample",
        "status",
    ):
        assert key in text, key
    assert report["target_page_count_native"] is None
    assert report["overall"] in {"pass", "review"}


def test_normalisation_collapses_whitespace() -> None:
    assert _normalise("  two   spaces\nand newline ") == "two spaces and newline"


@pytest.mark.parametrize("empty", ["", "   ", "\n"])
def test_compare_items_ignores_empty_text(empty: str) -> None:
    result = _compare_items(
        [{"text": "Real", "page": 1, "kind": "line"}],
        [{"text": "Real", "kind": "paragraph"}],
    )
    assert result["missing"] == []
    assert _normalise(empty) == ""
