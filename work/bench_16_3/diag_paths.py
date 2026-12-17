"""Diagnose why the DOCX copies were not staged."""

from __future__ import annotations

import json
from pathlib import Path

PROJECT = Path(r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27")
out = PROJECT / "outputs"
print("project exists:", PROJECT.exists())
print("outputs exists:", out.exists())
if out.exists():
    for entry in sorted(out.iterdir()):
        print(repr(entry.name), entry.stat().st_size)
candidates = [
    out / "QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.docx",
    out / "QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-1.docx",
]
print(json.dumps({str(c): c.exists() for c in candidates}, indent=2))
