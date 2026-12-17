"""Ad-hoc debug for two Workstream C failures (not part of the suite)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from docx import Document  # noqa: E402

from uvie.application.document_recreation_audit import (  # noqa: E402
    _compare_items,
    _docx_items,
    _merge_candidates,
    _split_claim,
)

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
texts = [item["text"] for item in docx]
print("split claim:", _split_claim("1. Question one", texts, {0, 1, 2}))
print("merge candidates:", _merge_candidates("1. Question one", texts, {0, 1, 2}, 2.0))
result = _compare_items(source, docx)
print("missing:", [i["text"] for i in result["missing"]])
print("extra:", [i["text"] for i in result["extra"]])
print("granularity:", [(i["text"], i["granularity"]) for i in result["granularity"]])

tmp = Path(__file__).parent / "debug_table.docx"
doc = Document()
doc.add_paragraph("Heading")
table = doc.add_table(rows=2, cols=2)
values = [["Particulars", "Amount"], ["Sales", "1000"]]
for r, row in enumerate(values):
    for c, value in enumerate(row):
        table.cell(r, c).text = value
doc.save(str(tmp))

doc = Document(str(tmp))
items, _ = _docx_items(doc, {})
print("docx items:", [(i["kind"], i["text"]) for i in items])
for row in doc.tables[0]._tbl.tr_lst:
    print("cells in row:", ["".join(tc.itertext()) for tc in row.tc_lst])
