"""Inspect why lxml itertext repeats cell text."""

from __future__ import annotations

from pathlib import Path

from docx import Document

tmp = Path(__file__).parent / "debug_table2.docx"
doc = Document()
table = doc.add_table(rows=1, cols=1)
table.cell(0, 0).text = "Particulars"
doc.save(str(tmp))

doc = Document(str(tmp))
tc = doc.tables[0]._tbl.tr_lst[0].tc_lst[0]
print("XML:", tc.xml)
print("itertext:", list(tc.itertext()))
print("plain:", "".join(tc.itertext()))
