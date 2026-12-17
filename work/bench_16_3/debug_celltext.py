"""Compare cell-text extraction strategies."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import _Cell

tmp = Path(__file__).parent / "debug_table3.docx"
doc = Document()
table = doc.add_table(rows=1, cols=2)
table.cell(0, 0).text = "Particulars"
table.cell(0, 1).text = "Amount 1000"
doc.save(str(tmp))

doc = Document(str(tmp))
table = doc.tables[0]
for tc in table._tbl.tr_lst[0].tc_lst:
    wt = "".join(node.text or "" for node in tc.iter(qn("w:t")))
    wrapped = " | ".join(p.text for p in _Cell(tc, table).paragraphs)
    print(f"w:t={wt!r} cell={wrapped!r}")
