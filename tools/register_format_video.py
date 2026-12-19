#!/usr/bin/env python3
"""Register a format-video production in learning.sqlite with format metadata.

Closes the feedback loop: analytics_report.py already pulls per-video performance;
with video_format/pillar/audience/topic_key on the videos row, formats can be compared
(CTR, retention, avg percentage viewed per format) once enough videos exist.

Usage:
  python3 tools/register_format_video.py data/percentages-g6 --video-id YOUTUBE_ID
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import learning_db  # noqa: E402


def main() -> None:
    prod = Path(sys.argv[1])
    video_id = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2].startswith("--") is False else None
    script = json.loads((prod / "scenes-script.json").read_text())
    meta = script["meta"]
    if not video_id:
        result = prod / "upload-result.json"
        if result.exists():
            video_id = json.loads(result.read_text()).get("video_id")
    if not video_id:
        raise SystemExit("no video id — pass --video-id or have upload-result.json")
    duration = None
    timing = prod / "timing.json"
    if timing.exists():
        duration = json.loads(timing.read_text())["total_seconds"]
    title = None
    um = prod / "upload-metadata.json"
    if um.exists():
        title = json.loads(um.read_text()).get("title")
    conn = learning_db.connect()
    learning_db.upsert_video(conn, {
        "video_id": video_id,
        "production_key": prod.name,
        "title": title,
        "subject": meta.get("subject"),
        "grade": meta.get("grade"),
        "topic": meta.get("topic"),
        "topic_key": meta.get("topic_key"),
        "duration_s": duration,
        "video_type": "format-video",
        "video_format": meta.get("format"),
        "pillar": meta.get("pillar"),
        "audience": meta.get("audience"),
    })
    conn.commit()
    print(f"registered {video_id}: format={meta.get('format')} pillar={meta.get('pillar')} topic_key={meta.get('topic_key')}")


if __name__ == "__main__":
    main()
