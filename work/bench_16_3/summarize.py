"""Summarise a validation_result JSON without dumping the whole document."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    name = sys.argv[1]
    payload = json.loads((HERE / "validation_results" / f"{name}.json").read_text("utf-8"))
    result = payload.get("result") or {}
    print(
        f"case={payload['case']} status={payload['status']} wall={payload['wall_ms']} ms "
        f"peak_rss={payload['peak_rss_mb']} MB"
    )
    for page in result.get("pages", []):
        vlm = page.get("vlm") or {}
        print(
            f"  page {page['page_number']}: {page['classification']} "
            f"profile={page['processing_profile']} status={page['status']} "
            f"ms={(page.get('timing_ms') or {}).get('page_processing_ms')} "
            f"vlm_used={vlm.get('used')} vlm_ms={(vlm.get('timing_ms') or {})} "
            f"tiles={(vlm.get('tiles') or {})}"
        )
        perception = page.get("perception") or {}
        ocr = perception.get("ocr") or {}
        if ocr:
            print(
                f"    ocr: duration_ms={(ocr.get('timing_ms') or {}).get('total')} "
                f"preprocessing={ocr.get('preprocessing')} "
                f"decision={json.dumps(ocr.get('preprocessing_decision'))[:220]}"
            )
        text_blocks = page.get("text_blocks") or []
        if text_blocks:
            print(
                f"    text_blocks={len(text_blocks)} first={text_blocks[0].get('text', '')[:80]!r}"
            )
    if "preprocessing_decision" in result:
        print(json.dumps(result, indent=2)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
