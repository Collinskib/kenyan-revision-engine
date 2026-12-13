from __future__ import annotations

import json
import subprocess
from pathlib import Path

import fitz


def convert_docx_to_pdf(docx_path: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / (docx_path.stem + ".pdf")
    if pdf_path.exists():
        return pdf_path
    subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(docx_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if not pdf_path.exists():
        raise FileNotFoundError(f"LibreOffice did not create {pdf_path}")
    return pdf_path


def ingest_pdf(pdf_path: Path, extracted_dir: Path, page_preview_dir: Path) -> dict:
    extracted_dir.mkdir(parents=True, exist_ok=True)
    page_preview_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf_path)
    pages = []
    text_parts = []
    for index, page in enumerate(doc, start=1):
        text = page.get_text("text")
        text_parts.append(f"\n\n--- PAGE {index} ---\n{text}")
        blocks = []
        for block in page.get_text("blocks"):
            x0, y0, x1, y1, block_text, *_ = block
            blocks.append({"bbox": [x0, y0, x1, y1], "text": block_text})
        images = [
            {"bbox": list(map(float, info["bbox"])), "width": info.get("width"), "height": info.get("height")}
            for info in page.get_image_info(xrefs=True)
        ]
        pages.append({"page": index, "width": page.rect.width, "height": page.rect.height, "blocks": blocks, "images": images})
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        pix.save(page_preview_dir / f"page-{index}.png")
    plain = "".join(text_parts)
    (extracted_dir / "plain-text.txt").write_text(plain, encoding="utf-8")
    manifest = {"pdf": str(pdf_path), "page_count": len(doc), "pages": pages}
    (extracted_dir / "document.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
