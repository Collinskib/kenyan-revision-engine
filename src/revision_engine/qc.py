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


def audio_stream_info(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=sample_rate,channels,codec_name",
            "-of", "json", str(path),
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    streams = json.loads(result.stdout).get("streams", [])
    return streams[0] if streams else {}


def caption_pixels_present(video_path: Path, qc_dir: Path) -> dict:
    frame_path = qc_dir / "caption-check-frame.png"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "2", "-i", str(video_path), "-frames:v", "1", str(frame_path)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        im = Image.open(frame_path).convert("RGB")
        bottom = im.crop((0, im.height - 150, im.width, im.height))
        pixels = bottom.getdata()
        bright = sum(1 for r, g, b in pixels if r > 210 and g > 210 and b > 210)
        ratio = bright / (bottom.width * bottom.height)
        return {"passed": ratio > 0.00015, "bright_pixel_ratio": ratio}
    except Exception as exc:
        return {"passed": False, "error": str(exc)[:200]}


def validate_sample(question_crop: Path, audio_paths: list[Path], video_path: Path, srt_path: Path, qc_dir: Path,
                    sections: list[dict] | None = None) -> dict:
    checks = []
    if question_crop.exists():
        im = Image.open(question_crop)
        checks.append({"name": "question_crop_exists", "passed": im.width > 400 and im.height > 150, "details": {"size": im.size}})
    else:
        checks.append({"name": "question_crop_exists", "passed": False})

    segmentation_path = qc_dir / "segmentation-report.json"
    if segmentation_path.exists():
        report = json.loads(segmentation_path.read_text(encoding="utf-8"))
        q001_crop = report.get("crops", {}).get("q001", {})
        source_verified = q001_crop.get("status") == "manual_override_verified" and bool(q001_crop.get("regions"))
        checks.append({"name": "question_source_region_verified", "passed": source_verified, "details": {"status": q001_crop.get("status")}})

    checks.append({"name": "audio_sections_generated", "passed": bool(audio_paths) and all(p.exists() and p.stat().st_size > 1000 for p in audio_paths), "details": {"count": len(audio_paths)}})
    checks.append({"name": "video_generated", "passed": video_path.exists() and video_path.stat().st_size > 100_000, "details": {"bytes": video_path.stat().st_size if video_path.exists() else 0}})
    checks.append({"name": "captions_generated", "passed": srt_path.exists() and "-->" in srt_path.read_text(encoding="utf-8"), "details": {}})

    if sections:
        attempt = next((s for s in sections if s.get("kind") == "attempt"), {})
        checks.append({"name": "attempt_pause_minimum", "passed": float(attempt.get("min_duration", 0)) >= 8, "details": {"seconds": attempt.get("min_duration", 0)}})
        checks.append({"name": "progressive_steps_present", "passed": sum(1 for s in sections if s.get("kind") == "step") >= 2, "details": {"step_count": sum(1 for s in sections if s.get("kind") == "step")}})

    if video_path.exists():
        duration = video_duration(video_path)
        checks.append({"name": "duration_reasonable", "passed": 55 <= duration <= 150, "details": {"duration_seconds": duration}})
        stream = audio_stream_info(video_path)
        checks.append({"name": "audio_master_48khz", "passed": int(stream.get("sample_rate", 0)) == 48000, "details": stream})
        caption_check = caption_pixels_present(video_path, qc_dir)
        checks.append({"name": "captions_visible_in_video", "passed": caption_check["passed"], "details": caption_check})

    report = {"overall_passed": all(c["passed"] for c in checks), "checks": checks, "manual_review_required": True, "source_rights_review_required": True}
    qc_dir.mkdir(parents=True, exist_ok=True)
    (qc_dir / "sample-qc-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
