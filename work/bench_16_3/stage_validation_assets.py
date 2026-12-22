"""Stage the real assets Workstream E needs into ``C:\\UVIE\\workspace``.

Only copies (never modifies) the read-only project inputs. The derived 28-page
scan is labelled as derived in the manifest; it is not a scanner artefact.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

WORKSPACE = Path(r"C:\UVIE\workspace")
PROJECT = Path(r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27")
OUT = Path(__file__).resolve().parent / "validation_assets"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    staged: list[dict[str, str]] = []

    copies = [
        (
            PROJECT / "outputs" / "QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.docx",
            WORKSPACE / "SET3_target.docx",
        ),
        (
            PROJECT / "outputs" / "QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-1.docx",
            WORKSPACE / "SET1_target.docx",
        ),
    ]
    for source, target in copies:
        if source.exists() and source != target:
            shutil.copy2(source, target)
            staged.append({"source": str(source), "target": str(target)})

    # High-resolution page for tile inference: rasterise SET-3 page 1 at 300 dpi
    # (a real page, not synthetic noise) so tiles contain real content.
    import pymupdf

    pdf = WORKSPACE / "SET3.pdf"
    hi = WORKSPACE / "SET3_p1_300dpi.png"
    if pdf.exists():
        doc = pymupdf.open(str(pdf))
        page = doc[0]
        pix = page.get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72))
        pix.save(str(hi))
        doc.close()
        staged.append({"source": f"{pdf}:page1@300dpi", "target": str(hi)})

    # Derived 28-page scanned document (>25 pages) from real SET-3 pages.
    derived = WORKSPACE / "SET3_derived_28p.pdf"
    if pdf.exists():
        source_doc = pymupdf.open(str(pdf))
        out_doc = pymupdf.open()
        count = source_doc.page_count
        for index in range(28):
            pix = source_doc[index % count].get_pixmap(matrix=pymupdf.Matrix(150 / 72, 150 / 72))
            page = out_doc.new_page(width=pix.width * 72 / 150, height=pix.height * 72 / 150)
            page.insert_image(page.rect, pixmap=pix)
        out_doc.save(str(derived))
        out_doc.close()
        source_doc.close()
        staged.append(
            {
                "source": "SET3.pdf pages rasterised at 150dpi, repeated to 28",
                "target": str(derived),
                "provenance": "derived",
            }
        )

    manifest = OUT / "staged_manifest.json"
    manifest.write_text(json.dumps(staged, indent=2), encoding="utf-8")
    print(json.dumps(staged, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
