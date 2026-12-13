from __future__ import annotations

import json
from pathlib import Path


def export_kaggle_payload(paper_id: str, qc_dir: Path, extracted_dir: Path, out_dir: Path) -> dict:
    report_path = qc_dir / "segmentation-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    questions = []
    for item in sorted(report["detected_question_starts"], key=lambda x: x["question_number"]):
        qid = item["question_id"]
        crop = report.get("crops", {}).get(qid, {}).get("parts", [None])[0]
        questions.append({
            "question_id": qid,
            "question_number": item["question_number"],
            "page": item["page"],
            "column": item["column"],
            "text": item["text_start"],
            "crop_path": crop,
            "extraction_status": "partial_text_requires_layout_completion",
        })
    payload = {
        "paper_id": paper_id,
        "subject": "Agriculture",
        "grade": "Grade 7",
        "questions": questions,
        "note": "Draft payload for Kaggle GPU inference. Use complete segmented question text when available; never publish unverified drafts.",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "questions_payload.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"payload": str(path), "questions": len(questions)}
