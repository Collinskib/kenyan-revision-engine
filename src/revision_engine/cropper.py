"""Layout-aware question cropper for two-column exam papers.

Reads questions in natural reading order (left column top-to-bottom, then
right column, per page), then crops each question as one or more column
segments. Segments are rendered from the PDF itself, so embedded diagrams
are captured automatically, then stacked vertically and auto-trimmed.
"""
from __future__ import annotations

import re
from pathlib import Path

import fitz
from PIL import Image

COL_SPLIT = 300
MARGIN_X0 = 24
MARGIN_X1 = 578
PAD_TOP = 6
PAD_BOTTOM = 10
ZOOM = 3


def question_starts(doc: fitz.Document) -> list[dict]:
    starts = []
    for page_index in range(len(doc)):
        page = doc[page_index]
        blocks = page.get_text("blocks")
        columns = {"left": [], "right": []}
        for b in blocks:
            x0, y0, x1, y1, text = b[0], b[1], b[2], b[3], b[4]
            col = "left" if x0 < COL_SPLIT else "right"
            columns[col].append((y0, x0, y1, x1, text))
        ordered = sorted(columns["left"]) + sorted(columns["right"])
        for y0, x0, y1, x1, text in ordered:
            first = text.strip().splitlines()[0].strip() if text.strip() else ""
            m = re.match(r"^(\d{1,2})\s*[.)]\s*\S", first)
            if m and x0 < 340:
                starts.append({
                    "number": int(m.group(1)),
                    "page": page_index,
                    "column": "left" if x0 < COL_SPLIT else "right",
                    "y": y0,
                    "x": x0,
                })
    return starts


def find_section_b(doc: fitz.Document) -> dict | None:
    for page_index in range(len(doc)):
        for b in doc[page_index].get_text("blocks"):
            if "SECTION B" in b[4]:
                return {"page": page_index, "column": "left" if b[0] < COL_SPLIT else "right", "y": b[1]}
    return None


def col_x(column: str) -> tuple[float, float]:
    if column == "left":
        return MARGIN_X0, COL_SPLIT + 2
    return COL_SPLIT + 10, MARGIN_X1


def segments_for(doc: fitz.Document, start: dict, end: dict) -> list[tuple[int, float, float, float, float]]:
    """Rectangles (page, x0, y0, x1, y1) covering a question in reading order."""
    positions = []
    for page_index in range(len(doc)):
        positions.append((page_index, "left"))
        positions.append((page_index, "right"))
    start_key = (start["page"], start["column"])
    end_key = (end["page"], end["column"])
    si = positions.index(start_key)
    ei = positions.index(end_key)
    page_height = doc[0].rect.height
    segs = []
    for idx in range(si, ei + 1):
        page, column = positions[idx]
        x0, x1 = col_x(column)
        y0 = start["y"] - PAD_TOP if idx == si else 4
        if idx == ei and (idx == si or end["y"] > 30):
            y1 = end["y"] - PAD_BOTTOM
        else:
            y1 = page_height - 8
        if y1 - y0 > 40:
            segs.append((page, x0, y0, x1, y1))
    return segs


def trim_white(img: Image.Image, threshold: int = 245) -> Image.Image:
    gray = img.convert("L")
    mask = gray.point(lambda px: 255 if px < threshold else 0)
    bbox = mask.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        pad = 8
        return img.crop((max(0, x0 - pad), max(0, y0 - pad), min(img.width, x1 + pad), min(img.height, y1 + pad)))
    return img


def assign_blocks(doc: fitz.Document, max_question: int = 20) -> dict[int, list[dict]]:
    """Assign every text block to its owning question using reading order:
    per page, left column top-to-bottom then right column.

    Question starts are only trusted inside the SECTION A region, at a
    column edge (x0 < 40 for left, 300-340 for right - continuation text is
    indented), and must follow the exact 1..N sequence.
    """
    assignments: dict[int, list[dict]] = {}
    in_section_a = False
    expected = 1
    current = None
    for page_index in range(len(doc)):
        columns = {"left": [], "right": []}
        for b in doc[page_index].get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                text = "".join(span["text"] for span in line["spans"])
                if not text.strip():
                    continue
                x0, y0, x1, y1 = line["bbox"]
                col = "left" if x0 < COL_SPLIT else "right"
                columns[col].append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "text": text + "\n", "page": page_index, "column": col})
        sa_y = next((b["y0"] for b in columns["left"] + columns["right"] if "SECTION A" in b["text"]), None)
        if sa_y is not None:
            columns["left"] = [b for b in columns["left"] if b["y0"] >= sa_y]
            columns["right"] = [b for b in columns["right"] if b["y0"] >= sa_y]
        sb_y = next((b["y0"] for b in columns["left"] + columns["right"] if "SECTION B" in b["text"]), None)
        if sb_y is not None:
            left = sorted((b for b in columns["left"] if b["y0"] < sb_y), key=lambda b: b["y0"])
            right = sorted((b for b in columns["right"] if b["y0"] < sb_y), key=lambda b: b["y0"])
            tail = [b for b in columns["left"] + columns["right"] if b["y0"] >= sb_y]
            ordered = left + right + sorted(tail, key=lambda b: b["y0"])
        else:
            ordered = sorted(columns["left"], key=lambda b: b["y0"]) + sorted(columns["right"], key=lambda b: b["y0"])
        section_b_seen = False
        for block in ordered:
            text = block["text"]
            if "SECTION A" in text:
                in_section_a = True
            if "SECTION B" in text:
                # Band ordering guarantees all section-A column content on this
                # page was already processed, so it is safe to close the paper here.
                section_b_seen = True
                current = None
                in_section_a = False
                continue
            first = text.strip().splitlines()[0].strip() if text.strip() else ""
            m = re.match(r"^(\d{1,2})\s*[.)] ?\S", first)
            at_edge = block["x0"] < 40 or 300 < block["x0"] < 340
            if in_section_a and m and at_edge and int(m.group(1)) == expected and expected <= max_question:
                current = expected
                assignments.setdefault(current, [])
                expected += 1
            if current is not None and in_section_a and expected <= max_question + 1:
                assignments.setdefault(current, []).append(block)
        if section_b_seen or expected > max_question:
            current = None
            if section_b_seen:
                in_section_a = False
    return assignments


def crop_questions(pdf_path: Path, out_dir: Path, max_question: int = 20) -> dict:
    doc = fitz.open(str(pdf_path))
    assignments = assign_blocks(doc, max_question)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    page_height = doc[0].rect.height
    numbers = sorted(assignments)
    for number in numbers:
        blocks = assignments[number]
        groups: dict[tuple[int, str], list[dict]] = {}
        for block in blocks:
            groups.setdefault((block["page"], block["column"]), []).append(block)
        group_keys = sorted(groups)
        # next question's first block per (page, column), for clamping leaks
        following = assignments.get(number + 1, [])
        rendered = []
        for gi, (page, column) in enumerate(group_keys):
            group = groups[(page, column)]
            x0, x1 = col_x(column)
            first_top = min(b["y0"] for b in group)
            last_bottom = max(b["y1"] for b in group)
            sb_page_y = next((b[1] for b in doc[page].get_text("blocks") if "SECTION B" in b[4]), None)
            column_bottom = (sb_page_y - 8) if sb_page_y else (page_height - 10)
            is_last_segment = gi == len(group_keys) - 1
            # Snap boundaries to whitespace midpoints between questions so no
            # line is ever clipped or leaked from a neighbour.
            prev_lines = assignments.get(number - 1, []) if gi == 0 else []
            same_col_prev = [b for b in prev_lines if b["page"] == page and b["column"] == column]
            if same_col_prev:
                y0 = (max(b["y1"] for b in same_col_prev) + first_top) / 2
            elif gi == 0:
                y0 = first_top - 6
            else:
                y0 = 2
            if not is_last_segment:
                # question continues in another column/page: everything down to
                # the column bottom belongs to it (diagrams included)
                y1 = column_bottom
            else:
                same_col_next = [b for b in following if b["page"] == page and b["column"] == column]
                if same_col_next:
                    y1 = (last_bottom + min(b["y0"] for b in same_col_next)) / 2
                else:
                    y1 = min(last_bottom + 6, column_bottom)
            if y1 - y0 < 30:
                continue
            pix = doc[page].get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM), clip=fitz.Rect(x0, max(0, y0), x1, y1))
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            rendered.append(trim_white(img))
        if not rendered:
            continue
        width = max(im.width for im in rendered)
        height = sum(im.height for im in rendered) + 6 * (len(rendered) - 1)
        composite = Image.new("RGB", (width, height), "white")
        y = 0
        for im in rendered:
            composite.paste(im, (0, y))
            y += im.height + 6
        qid = f"q{number:03d}"
        target = out_dir / f"{qid}-part1.png"
        composite.save(target)
        manifest[qid] = {"path": str(target), "segments": len(rendered), "size": composite.size}
    return manifest
