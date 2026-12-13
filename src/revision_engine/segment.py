from __future__ import annotations

import json
import re
from pathlib import Path

import fitz

# Coordinates are PDF points. q001 is manually verified for the first MVP sample.
# Later papers can add overrides while the automatic segmenter is being improved.
CROP_OVERRIDES = {
    "grade7-agriculture-end-t2-2026": {
        "q001": [{"page": 1, "rect": [22, 706, 301, 824]}]
    }
}


def discover_question_starts(pdf_path: Path) -> list[dict]:
    doc = fitz.open(pdf_path)
    starts = []
    pattern = re.compile(r"^(\d{1,2})\s*[\.]?\s*(?:[A-Z]|\(|$)")
    for page_index, page in enumerate(doc, start=1):
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"]).strip()
                match = pattern.match(text)
                if not match:
                    continue
                number = int(match.group(1))
                if not 1 <= number <= 60:
                    continue
                x0, y0, x1, y1 = line["bbox"]
                if y0 < 650 and page_index == 1:
                    continue  # instructions and examiner table on the cover page
                starts.append({
                    "question_number": number,
                    "question_id": f"q{number:03d}",
                    "page": page_index,
                    "bbox": [x0, y0, x1, y1],
                    "column": "left" if x0 < 300 else "right",
                    "text_start": text[:160],
                })
    deduped = []
    seen = set()
    for item in starts:
        key = (item["question_number"], item["page"], round(item["bbox"][0], 1), round(item["bbox"][1], 1))
        if key not in seen:
            deduped.append(item)
            seen.add(key)
    return deduped


def crop_questions(pdf_path: Path, paper_id: str, out_dir: Path, zoom: float = 3.0) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf_path)
    crops = {}
    overrides = CROP_OVERRIDES.get(paper_id, {})
    for question_id, regions in overrides.items():
        pieces = []
        for region_index, region in enumerate(regions, start=1):
            page = doc[region["page"] - 1]
            rect = fitz.Rect(*region["rect"]) & page.rect
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect, alpha=False)
            path = out_dir / f"{question_id}-part{region_index}.png"
            pix.save(path)
            pieces.append(str(path))
        crops[question_id] = {"parts": pieces, "regions": regions, "status": "manual_override_verified" if len(pieces) == 1 else "manual_override_stitched"}
    return crops


def write_segmentation_report(pdf_path: Path, paper_id: str, out_dir: Path, qc_dir: Path) -> dict:
    starts = discover_question_starts(pdf_path)
    crops = crop_questions(pdf_path, paper_id, out_dir)
    report = {
        "paper_id": paper_id,
        "detected_question_starts": starts,
        "detected_count": len({s["question_number"] for s in starts}),
        "crops": crops,
        "autonomy_note": "q001 uses a verified manual crop override. Cross-column and cross-page automatic stitching is intentionally gated for human review.",
    }
    qc_dir.mkdir(parents=True, exist_ok=True)
    (qc_dir / "segmentation-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
