from pathlib import Path

import fitz
from docx import Document

from uvie.application.document_recreation_audit import DocumentRecreationAudit


def _make_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=1008)
    page.insert_text((56, 50), "CHENNAI SAHODAYA SCHOOLS COMPLEX")
    page.insert_text((56, 80), "1. Question one")
    page.insert_text((56, 100), "2. Question two")
    doc.save(path)
    doc.close()


def _make_docx(path: Path) -> None:
    doc = Document()
    section = doc.sections[0]
    section.page_width = __import__("docx.shared", fromlist=["Inches"]).Inches(8.5)
    section.page_height = __import__("docx.shared", fromlist=["Inches"]).Inches(14.0)
    doc.add_paragraph("DAV Public School, Cantt. Area, Gaya Jee")
    doc.add_paragraph("1. Question one")
    doc.add_paragraph("2. Question two")
    doc.save(path)


def test_audit_basic(tmp_path: Path) -> None:
    pdf = tmp_path / "source.pdf"
    docx = tmp_path / "target.docx"
    _make_pdf(pdf)
    _make_docx(docx)
    audit = DocumentRecreationAudit()
    report = audit.audit(str(pdf), str(docx))
    assert report["source_page_count"] == 1
    assert "checks" in report
    assert report["checks"]["school_name"]["status"] == "pass"
    assert report["checks"]["text_content"]["missing_count"] == 0
    assert report["checks"]["question_numbering"]["status"] == "pass"
    assert report["checks"]["page_size"]["status"] == "pass"
    assert report["overall"] in ("pass", "review")


def test_audit_missing_file_raises(tmp_path: Path) -> None:
    pdf = tmp_path / "source.pdf"
    _make_pdf(pdf)
    audit = DocumentRecreationAudit()
    try:
        audit.audit(str(pdf), str(tmp_path / "missing.docx"))
    except FileNotFoundError:
        return
    raise AssertionError("expected FileNotFoundError")
