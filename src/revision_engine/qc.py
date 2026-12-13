from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image


def video_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return float(result.stdout.strip())


def validate_sample(question_crop: Path, audio_paths: list[Path], video_path: Path, srt_path: Path, qc_dir: Path) -> dict:
    checks = []
    if question_crop.exists():
        im = Image.open(question_crop)
        checks.append({"name": "question_crop_exists", "passed": im.width > 400 and im.height > 150, "details": {"size": im.size}})
    else:
        checks.append({"name": "question_crop_exists", "passed": False})
    checks.append({"name": "audio_sections_generated", "passed": bool(audio_paths) and all(p.exists() and p.stat().st_size > 1000 for p in audio_paths), "details": {"count": len(audio_paths)}})
    checks.append({"name": "video_generated", "passed": video_path.exists() and video_path.stat().st_size > 100_000, "details": {"bytes": video_path.stat().st_size if video_path.exists() else 0}})
    checks.append({"name": "captions_generated", "passed": srt_path.exists() and "-->" in srt_path.read_text(encoding="utf-8"), "details": {}})
    if video_path.exists():
        duration = video_duration(video_path)
        checks.append({"name": "duration_reasonable", "passed": 30 <= duration <= 420, "details": {"duration_seconds": duration}})
    report = {"overall_passed": all(c["passed"] for c in checks), "checks": checks, "manual_review_required": True}
    qc_dir.mkdir(parents=True, exist_ok=True)
    (qc_dir / "sample-qc-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
