"""CLI for producing one vertical educational Short."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.shorts import produce_short  # noqa: E402
import learning_db  # noqa: E402


def register(manifest):
    conn = learning_db.connect()
    learning_db.upsert_short(conn, {
        "content_id": manifest["content_id"],
        "question_id": manifest["question_id"],
        "format": manifest["format"],
        "subject": manifest["subject"],
        "grade": manifest["grade"],
        "topic": manifest["topic"],
        "related_longform": manifest["related_longform"],
        "production_version": manifest["production_version"],
        "script_hash": hashlib.sha256(Path(manifest["script_path"]).read_bytes()).hexdigest()[:16],
        "video_path": manifest["video_path"],
        "status": "produced-awaiting-qa",
    })
    learning_db.link_short(conn, manifest["content_id"], "source_question", manifest["question_id"])
    learning_db.link_short(conn, manifest["content_id"], "related_longform", manifest["related_longform"])
    conn.commit(); conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ROOT / "data/answers/grade7-agriculture-end-t2-2026.json"))
    ap.add_argument("--format", default="exam_challenge", choices=["exam_challenge", "visual_id", "concept_revision", "exam_mistake", "rapid_fire"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--question-id")
    args = ap.parse_args()
    manifest = produce_short(Path(args.answers), args.format, ROOT, force=args.force, question_id=args.question_id)
    register(manifest)
    print(json.dumps({
        "content_id": manifest["content_id"],
        "video": manifest["video_path"],
        "duration": manifest["duration_s"],
        "manifest": str(Path(manifest["video_path"]).parent / "production-manifest.json"),
        "metadata": manifest["youtube_metadata"],
    }, indent=2))


if __name__ == "__main__":
    main()
