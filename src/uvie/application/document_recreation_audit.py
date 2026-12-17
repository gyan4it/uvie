"""Document recreation audit profile (PDF -> DOCX).

Produces a structured discrepancy report comparing a source PDF to a
recreated DOCX. Distinguishes measured (PDF native/CV), extracted
(document properties), and inferred (model) information.

Phase 16.3 Workstream C realigns the text comparison with document structure:

* every compared item carries its page and structural kind (``line``,
  ``table_cell``, ``paragraph``, ``header``, ``footer``);
* a line that was only *split* or *merged* between source and target is
  reported as a granularity match, not as a false missing/extra pair;
* genuine differences are reported separately as ``missing``, ``extra`` and
  ``changed``;
* every source page is additionally compared at whole-page-text level, so a
  page that lost words is visible even when line segmentation differs;
* all pre-existing output fields are retained.
"""

from __future__ import annotations

import difflib
import os
import re
from collections import defaultdict, deque
from typing import Any

from docx import Document
from docx.table import _Cell

from uvie.application.image_comparison import ImageComparator
from uvie.media.pdf_ingestor import PdfIngestor

DEFAULT_SCHOOL_NAME = "CHENNAI SAHODAYA SCHOOLS COMPLEX"
DEFAULT_SCHOOL_REPLACEMENT = "DAV Public School, Cantt. Area, Gaya Jee"

#: Minimum ``difflib`` ratio for two unmatched items to be reported as
#: "changed" rather than as an unrelated missing/extra pair.
CHANGED_SIMILARITY_THRESHOLD = 0.8

#: Two spans belong to the same visual line when their vertical overlap is at
#: least this fraction of the shorter span height.
LINE_OVERLAP_RATIO = 0.5

#: A source line contained in a single target item only counts as a merge when
#: that target item is at least this many times longer in words. Without the
#: ratio, a genuine one-word addition ("partnership" -> "partnership firms")
#: would be silently excused as granularity noise.
MERGE_LENGTH_RATIO = 2.0


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _substitute(text: str, mapping: dict[str, str]) -> str:
    for old, new in mapping.items():
        text = text.replace(old, new)
    return text


def _inside_any(box: list[float] | None, boxes: list[list[float]]) -> bool:
    if not box or not boxes:
        return False
    cx = (box[0] + box[2]) / 2.0
    cy = (box[1] + box[3]) / 2.0
    for x0, y0, x1, y1 in boxes:
        if x0 <= cx <= x1 and y0 <= cy <= y1:
            return True
    return False


def _group_spans_into_lines(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cluster PDF text spans into visual lines by vertical overlap."""
    ordered = sorted(spans, key=lambda s: (s["bbox"][1], s["bbox"][0]))
    groups: list[dict[str, Any]] = []
    for span in ordered:
        x0, y0, x1, y1 = (float(v) for v in span["bbox"][:4])
        placed = False
        for group in groups:
            overlap = min(y1, group["y1"]) - max(y0, group["y0"])
            height = min(y1 - y0, group["y1"] - group["y0"]) or 1.0
            if overlap / height >= LINE_OVERLAP_RATIO:
                group["spans"].append(span)
                group["y0"] = min(y0, group["y0"])
                group["y1"] = max(y1, group["y1"])
                group["bbox"] = [
                    min(group["bbox"][0], x0),
                    min(group["bbox"][1], y0),
                    max(group["bbox"][2], x1),
                    max(group["bbox"][3], y1),
                ]
                placed = True
                break
        if not placed:
            groups.append({"y0": y0, "y1": y1, "bbox": [x0, y0, x1, y1], "spans": [span]})
    return groups


def _source_items(
    pdf_info: dict[str, Any],
    name_map: dict[str, str],
    table_boxes_by_page: dict[int, list[list[float]]],
) -> list[dict[str, Any]]:
    """Build page-tagged, structurally classified source text items."""
    items: list[dict[str, Any]] = []
    for page in pdf_info.get("pages", []):
        page_number = page.get("page_number")
        boxes = table_boxes_by_page.get(int(page_number or 0), [])
        spans = page.get("text_spans") or []
        if spans:
            for group in _group_spans_into_lines(spans):
                ordered = sorted(group["spans"], key=lambda s: float(s["bbox"][0]))
                raw = " ".join(str(s.get("text") or "") for s in ordered)
                text = _substitute(_normalise(raw), name_map)
                if not text:
                    continue
                items.append(
                    {
                        "text": text,
                        "page": page_number,
                        "kind": ("table_cell" if _inside_any(group["bbox"], boxes) else "line"),
                        "bbox": [round(float(v), 2) for v in group["bbox"]],
                        "span_count": len(group["spans"]),
                    }
                )
        else:
            for line in (page.get("native_text") or "").splitlines():
                text = _substitute(_normalise(line), name_map)
                if text:
                    items.append(
                        {
                            "text": text,
                            "page": page_number,
                            "kind": "line",
                            "bbox": None,
                            "span_count": 1,
                        }
                    )
    return items


def _docx_items(
    doc: Any, name_map: dict[str, str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (comparable items, header/footer items) from the DOCX."""
    items: list[dict[str, Any]] = []
    for index, paragraph in enumerate(doc.paragraphs):
        text = _substitute(_normalise(paragraph.text), name_map)
        if text:
            items.append({"text": text, "kind": "paragraph", "index": index, "page": None})

    for table_index, table in enumerate(doc.tables):
        # Iterate the real <w:tc> elements: python-docx's ``row.cells`` repeats
        # the same element for merged cells, which double-counts their text.
        for row_index, row in enumerate(table._tbl.tr_lst):
            for column_index, tc in enumerate(row.tc_lst):
                cell = _Cell(tc, table)
                text = _substitute(_normalise(" ".join(p.text for p in cell.paragraphs)), name_map)
                if text:
                    items.append(
                        {
                            "text": text,
                            "kind": "table_cell",
                            "table": table_index,
                            "row": row_index,
                            "column": column_index,
                            "page": None,
                        }
                    )

    running: list[dict[str, Any]] = []
    for section in doc.sections:
        for part, name in ((section.header, "header"), (section.footer, "footer")):
            for paragraph in part.paragraphs:
                text = _substitute(_normalise(paragraph.text), name_map)
                if text:
                    running.append({"text": text, "kind": name, "page": None})
    return items, running


def _words(text: str) -> list[str]:
    return (text or "").split()


def _find_run(haystack: list[str], needle: list[str]) -> int | None:
    """Index of the first contiguous occurrence of ``needle`` in ``haystack``."""
    if not needle or len(needle) > len(haystack):
        return None
    limit = len(haystack) - len(needle)
    for start in range(limit + 1):
        if haystack[start : start + len(needle)] == needle:
            return start
    return None


def _remove_run(haystack: list[str], needle: list[str]) -> list[str] | None:
    """Remove the first occurrence of ``needle``; ``None`` when absent."""
    start = _find_run(haystack, needle)
    if start is None:
        return None
    return haystack[:start] + haystack[start + len(needle) :]


def _split_claim(text: str, docx_texts: list[str], unavailable: set[int]) -> list[int] | None:
    """Targets that, concatenated, reproduce ``text`` exactly.

    This is the "target split one source line" case. It is exact: the joined
    words must equal the source words, nothing added and nothing lost.
    """
    source_words = _words(text)
    if len(source_words) < 2:
        return None
    for start in range(len(docx_texts)):
        if start in unavailable:
            continue
        joined: list[str] = []
        run: list[int] = []
        for end in range(start, len(docx_texts)):
            if end in unavailable:
                break
            joined.extend(_words(docx_texts[end]))
            run.append(end)
            if len(joined) > len(source_words):
                break
            if len(run) > 1 and joined == source_words:
                return run
    return None


def _merge_candidates(
    text: str, docx_texts: list[str], unavailable: set[int], min_ratio: float
) -> list[tuple[int, list[str]]]:
    """Targets long enough to be a merge, with the words this line leaves over.

    A target only qualifies when it contains the source line *and* is at least
    ``min_ratio`` times longer, so a one-word edit is never excused as a merge.
    """
    source_words = _words(text)
    if len(source_words) < 2:
        return []
    candidates: list[tuple[int, list[str]]] = []
    for index, candidate in enumerate(docx_texts):
        if index in unavailable or candidate == text:
            continue
        candidate_words = _words(candidate)
        if len(candidate_words) < min_ratio * len(source_words):
            continue
        residual = _remove_run(candidate_words, source_words)
        if residual is not None:
            candidates.append((index, residual))
    return candidates


def _is_granularity_match(text: str, docx_texts: list[str]) -> bool:
    """True when ``text`` has a split or merge *shape* in the target.

    Shape alone is not proof: :func:`_compare_items` additionally requires the
    leftover words of a merge to be explained by other source lines.
    """
    if _split_claim(text, docx_texts, set()) is not None:
        return True
    return bool(_merge_candidates(text, docx_texts, set(), MERGE_LENGTH_RATIO))


def _granularity_entry(
    source_item: dict[str, Any],
    kind: str,
    docx_texts: list[str],
    targets: list[int],
    partners: list[int],
    source_items: list[dict[str, Any]],
) -> dict[str, Any]:
    entry = dict(source_item)
    entry["granularity"] = kind
    entry["docx_items"] = [docx_texts[index] for index in targets]
    entry["partner_source_items"] = [source_items[index]["text"] for index in partners]
    return entry


def _compare_items(
    source_items: list[dict[str, Any]], docx_items: list[dict[str, Any]]
) -> dict[str, Any]:
    """Compare at item level, separating granularity noise from real drift.

    Order of resolution:

    1. exact one-to-one matches;
    2. split claims — one source line reproduced by consecutive targets;
    3. merge claims — one target reproducing several source lines, accepted
       only when *every* word left over after this line is explained by other
       unmatched source lines;
    4. everything still unmatched is ``changed`` (similarity >= threshold) or
       genuinely ``missing``/``extra``.
    """
    source_texts = [item["text"] for item in source_items]
    docx_texts = [item["text"] for item in docx_items]

    available: dict[str, deque[int]] = defaultdict(deque)
    for index, text in enumerate(docx_texts):
        available[text].append(index)

    matched_source: set[int] = set()
    matched_docx: set[int] = set()
    for index, text in enumerate(source_texts):
        if available.get(text):
            docx_index = available[text].popleft()
            matched_source.add(index)
            matched_docx.add(docx_index)

    claimed: set[int] = set()
    granularity: list[dict[str, Any]] = []
    unmatched_source: list[int] = []
    for index, text in enumerate(source_texts):
        if index in matched_source:
            continue
        split_targets = _split_claim(text, docx_texts, claimed | matched_docx)
        if split_targets is not None:
            claimed.update(split_targets)
            granularity.append(
                _granularity_entry(
                    source_items[index], "split", docx_texts, split_targets, [], source_items
                )
            )
        else:
            unmatched_source.append(index)

    # Merge claims: a target may absorb several source lines, but only when its
    # leftover words are fully explained by those other source lines.
    absorbed: set[int] = set()
    resolved: set[int] = set()
    for index in list(unmatched_source):
        if index in resolved:
            continue
        text = source_texts[index]
        for target_index, residual in _merge_candidates(
            text, docx_texts, claimed | matched_docx, MERGE_LENGTH_RATIO
        ):
            leftover = residual
            partners: list[int] = []
            for other in unmatched_source:
                if other == index or other in resolved:
                    continue
                reduced = _remove_run(leftover, _words(source_texts[other]))
                if reduced is None or reduced == leftover:
                    continue
                leftover = reduced
                partners.append(other)
            if leftover:
                continue
            claimed.add(target_index)
            absorbed.update(partners)
            resolved.add(index)
            resolved.update(partners)
            granularity.append(
                _granularity_entry(
                    source_items[index],
                    "merge",
                    docx_texts,
                    [target_index],
                    partners,
                    source_items,
                )
            )
            break

    still_unmatched = [index for index in unmatched_source if index not in resolved]
    unused_docx = [i for i in range(len(docx_texts)) if i not in matched_docx and i not in claimed]
    changed: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    consumed: set[int] = set()

    for index in still_unmatched:
        best_index = None
        best_ratio = 0.0
        for candidate in unused_docx:
            if candidate in consumed:
                continue
            ratio = difflib.SequenceMatcher(
                None, source_texts[index], docx_texts[candidate]
            ).ratio()
            if ratio > best_ratio:
                best_ratio, best_index = ratio, candidate
        if best_index is not None and best_ratio >= CHANGED_SIMILARITY_THRESHOLD:
            consumed.add(best_index)
            changed.append(
                {
                    "page": source_items[index].get("page"),
                    "kind": source_items[index].get("kind"),
                    "source": source_texts[index],
                    "docx": docx_texts[best_index],
                    "similarity": round(best_ratio, 3),
                }
            )
        else:
            missing.append(source_items[index])

    extra = [docx_items[index] for index in unused_docx if index not in consumed]

    return {
        "missing": missing,
        "extra": extra,
        "changed": changed,
        "granularity": granularity,
    }


def _page_text_audit(
    pdf_info: dict[str, Any],
    name_map: dict[str, str],
    docx_haystack: str,
) -> list[dict[str, Any]]:
    """Compare each source page against the whole target text."""
    docx_words = set(docx_haystack.split())
    pages: list[dict[str, Any]] = []
    for page in pdf_info.get("pages", []):
        text = _substitute(_normalise(page.get("native_text") or ""), name_map)
        if not text:
            continue
        words = text.split()
        missing_words = [word for word in words if word not in docx_words]
        pages.append(
            {
                "page": page.get("page_number"),
                "page_type": page.get("page_type"),
                "word_count": len(words),
                "page_text_present": text in docx_haystack,
                "missing_word_count": len(missing_words),
                "missing_word_sample": missing_words[:10],
            }
        )
    return pages


class DocumentRecreationAudit:
    """Audit a recreated DOCX against its source PDF."""

    def __init__(self) -> None:
        self._pdf = PdfIngestor()
        self._comparator = ImageComparator()

    def audit(
        self,
        source_pdf: str,
        target_docx: str,
        rendered_source_images: list[str] | None = None,
        rendered_target_images: list[str] | None = None,
    ) -> dict[str, Any]:
        if not os.path.exists(source_pdf):
            raise FileNotFoundError(f"Source PDF not found: {source_pdf}")
        if not os.path.exists(target_docx):
            raise FileNotFoundError(f"Target DOCX not found: {target_docx}")

        pdf_info = self._pdf.ingest(source_pdf)
        doc = Document(target_docx)

        # ---- Native document properties (extracted) ----
        section = doc.sections[0]
        target_page_width_in = getattr(section.page_width, "inches", None)
        target_page_height_in = getattr(section.page_height, "inches", None)
        source_page = pdf_info["pages"][0] if pdf_info["pages"] else {}
        source_w_in = (source_page.get("width") or 0) / 72.0
        source_h_in = (source_page.get("height") or 0) / 72.0

        page_size_match = (
            target_page_width_in is not None
            and target_page_height_in is not None
            and abs(target_page_width_in - source_w_in) < 0.05
            and abs(target_page_height_in - source_h_in) < 0.05
        )

        # margins (record both; no pass/fail threshold)
        source_margins_pt = self._estimate_source_margins(pdf_info)
        margin_check = {
            "source_left_in": source_margins_pt.get("left", 0) / 72.0,
            "source_right_in": source_margins_pt.get("right", 0) / 72.0,
            "source_top_in": source_margins_pt.get("top", 0) / 72.0,
            "source_bottom_in": source_margins_pt.get("bottom", 0) / 72.0,
            "target_left_in": getattr(section.left_margin, "inches", None),
            "target_right_in": getattr(section.right_margin, "inches", None),
            "target_top_in": getattr(section.top_margin, "inches", None),
            "target_bottom_in": getattr(section.bottom_margin, "inches", None),
        }

        # ---- Tables (measured first: table boxes classify source text) ----
        table_boxes_by_page: dict[int, list[list[float]]] = {}
        try:
            import pdfplumber

            pdf_tables = 0
            pdf_table_shapes = []
            with pdfplumber.open(source_pdf) as pdfpl:
                for page_index, page in enumerate(pdfpl.pages, start=1):
                    found = page.find_tables() or []
                    boxes = []
                    for table in found:
                        bbox = getattr(table, "bbox", None)
                        if bbox:
                            boxes.append([float(v) for v in bbox])
                        data = table.extract() or []
                        pdf_tables += 1
                        pdf_table_shapes.append((len(data), len(data[0]) if data else 0))
                    table_boxes_by_page[page_index] = boxes
        except Exception:
            pdf_tables = None
            pdf_table_shapes = []

        docx_tables = len(doc.tables)
        docx_shapes = [(len(t.rows), len(t.columns)) for t in doc.tables]
        tables_check = {
            "source_table_count": pdf_tables,
            "docx_table_count": docx_tables,
            "source_shapes": pdf_table_shapes,
            "docx_shapes": docx_shapes,
            "status": "pass" if pdf_tables == docx_tables else "fail",
        }

        # ---- Text content comparison (page- and structure-aware) ----
        name_map = {DEFAULT_SCHOOL_NAME: DEFAULT_SCHOOL_REPLACEMENT}
        source_items = _source_items(pdf_info, name_map, table_boxes_by_page)
        docx_items, running_items = _docx_items(doc, name_map)

        comparison = _compare_items(source_items, docx_items)
        missing = comparison["missing"]
        extra = comparison["extra"]
        changed = comparison["changed"]
        granularity = comparison["granularity"]

        docx_haystack = " ".join(item["text"] for item in docx_items)
        pages = _page_text_audit(pdf_info, name_map, docx_haystack)

        kind_counts: dict[str, int] = defaultdict(int)
        for item in source_items:
            kind_counts[str(item["kind"])] += 1
        docx_kind_counts: dict[str, int] = defaultdict(int)
        for item in docx_items:
            docx_kind_counts[str(item["kind"])] += 1

        text_check = {
            # Pre-existing fields (kept).
            "source_line_count": len(source_items),
            "docx_line_count": len(docx_items),
            "missing_count": len(missing),
            "extra_count": len(extra),
            "missing_sample": [item["text"] for item in missing[:10]],
            "extra_sample": [item["text"] for item in extra[:10]],
            "status": "pass" if not missing and not extra else "fail",
            # Phase 16.3 additions.
            "changed_count": len(changed),
            "changed_sample": changed[:10],
            "granularity_matched_count": len(granularity),
            "granularity_matched_sample": [item["text"] for item in granularity[:10]],
            "missing_items": missing[:20],
            "extra_items": extra[:20],
            "source_structure": {
                "lines": kind_counts.get("line", 0),
                "table_cells": kind_counts.get("table_cell", 0),
                "span_count": sum(int(item["span_count"]) for item in source_items),
            },
            "docx_structure": {
                "paragraphs": docx_kind_counts.get("paragraph", 0),
                "table_cells": docx_kind_counts.get("table_cell", 0),
                "header_items": sum(1 for i in running_items if i["kind"] == "header"),
                "footer_items": sum(1 for i in running_items if i["kind"] == "footer"),
            },
            "comparison_levels": ["visual_line", "whole_page_text"],
            "page_text": pages,
            "normalisation": (
                "whitespace collapsed; case preserved; school name substituted before "
                "comparison so the rename is not reported as drift"
            ),
            "granularity_rule": (
                "a source line contained in a longer target paragraph, or spanning two "
                "or more consecutive target paragraphs, is a split/merge, not a loss"
            ),
        }

        # ---- Question numbering ----
        q_pattern = re.compile(r"^\d+\.")
        src_q = sum(1 for item in source_items if q_pattern.match(item["text"]))
        doc_q = sum(1 for item in docx_items if q_pattern.match(item["text"]))
        numbering_check = {
            "source_question_lines": src_q,
            "docx_question_lines": doc_q,
            "status": "pass" if src_q == doc_q else "fail",
        }

        # ---- Images / logo ----
        inline_shapes = len(doc.inline_shapes)
        images_check = {
            "docx_inline_shapes": inline_shapes,
            "status": "pass" if inline_shapes >= 1 else "fail",
        }

        # ---- School name replacement ----
        all_text = " \n ".join(item["text"] for item in docx_items)
        old_count = all_text.lower().count(DEFAULT_SCHOOL_NAME.lower())
        new_count = all_text.count(DEFAULT_SCHOOL_REPLACEMENT)
        name_check = {
            "old_name_count": old_count,
            "new_name_count": new_count,
            "status": "pass" if old_count == 0 and new_count > 0 else "fail",
        }

        # ---- Header/footer ----
        header_text = (
            doc.sections[0].header.paragraphs[0].text if doc.sections[0].header.paragraphs else ""
        )
        footer_text = (
            doc.sections[0].footer.paragraphs[0].text if doc.sections[0].footer.paragraphs else ""
        )
        source_full_text = " ".join(
            _substitute(_normalise(p.get("native_text") or ""), name_map)
            for p in pdf_info.get("pages", [])
        )
        hf_check = {
            "header_text": header_text,
            "footer_text": footer_text,
            "header_empty": header_text.strip() == "",
            "footer_has_page_field": "PAGE" in doc.sections[0].footer.paragraphs[0]._p.xml,
            "running_text_items": running_items,
            "header_present_in_source": (
                _normalise(header_text) in source_full_text if header_text.strip() else None
            ),
            "footer_present_in_source": (
                _normalise(footer_text) in source_full_text if footer_text.strip() else None
            ),
            "status": "pass" if header_text.strip() == "" else "fail",
        }

        # ---- Rendered image comparison (optional) ----
        visual_check = None
        if (
            rendered_source_images
            and rendered_target_images
            and len(rendered_source_images) == len(rendered_target_images)
        ):
            diffs = []
            for s, t in zip(rendered_source_images, rendered_target_images, strict=False):
                try:
                    r = self._comparator.compare(s, t, method="pixel_difference")
                    diffs.append(r)
                except Exception as exc:
                    diffs.append({"error": str(exc)})
            visual_check = {
                "page_count_source": len(rendered_source_images),
                "page_count_target": len(rendered_target_images),
                "per_page": diffs,
                "status": "pass"
                if all(
                    d.get("pixel_difference", 1) < 0.25 for d in diffs if "pixel_difference" in d
                )
                else "review",
            }

        # ---- Overall ----
        checks = {
            "page_size": {
                "status": "pass" if page_size_match else "fail",
                "source": f"{source_w_in:.2f}x{source_h_in:.2f}in",
                "target": f"{target_page_width_in}x{target_page_height_in}in",
            },
            "margins": margin_check,
            "text_content": text_check,
            "question_numbering": numbering_check,
            "tables": tables_check,
            "images_logo": images_check,
            "school_name": name_check,
            "header_footer": hf_check,
        }
        if visual_check:
            checks["visual"] = visual_check

        overall = (
            "pass"
            if all(
                (v.get("status") == "pass")
                for v in checks.values()
                if isinstance(v, dict) and "status" in v
            )
            else "review"
        )

        return {
            "source_pdf": source_pdf,
            "target_docx": target_docx,
            "source_page_count": pdf_info["page_count"],
            "target_page_count_native": None,  # DOCX has no native page count
            "checks": checks,
            "overall": overall,
            "limitations": [
                "DOCX has no native page count; use rendered images for pagination.",
                "Table column widths are inferred, not measured from PDF.",
                "Visual comparison requires rendered images (optional).",
                "Some formatting properties are inferred, not extracted.",
                "Target text items carry DOCX order, not page numbers; page attribution "
                "is only available on the source side.",
                "Table-cell classification on the source side relies on pdfplumber table "
                "detection; if that fails, items stay classified as lines.",
            ],
        }

    @staticmethod
    def _estimate_source_margins(pdf_info: dict[str, Any]) -> dict[str, float]:
        page = pdf_info.get("pages", [{}])[0] if pdf_info.get("pages") else {}
        spans = page.get("text_spans", [])
        if not spans:
            return {"left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0}
        xs0 = [s["bbox"][0] for s in spans]
        xs1 = [s["bbox"][2] for s in spans]
        ys0 = [s["bbox"][1] for s in spans]
        ys1 = [s["bbox"][3] for s in spans]
        w = page.get("width", 0)
        h = page.get("height", 0)
        return {
            "left": min(xs0),
            "right": w - max(xs1),
            "top": min(ys0),
            "bottom": h - max(ys1),
        }
