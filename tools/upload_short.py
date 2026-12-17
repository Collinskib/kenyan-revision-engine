"""Human-approved upload integration for produced Shorts.

The approval flag is deliberate: this tool refuses to upload unless the operator
confirms the QA report and content have been reviewed.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import learning_db

ROOT = Path(__file__).resolve().parent.parent
UPLOADER = Path("/home/collins/Documents/youtube-uploader/upload_video.py")


def upload_short(manifest_path, human_approved=False, privacy="private", publish_at=None):
    if not human_approved:
        raise SystemExit("refusing upload: pass --human-approved only after reviewing QA and the video")
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text())
    qa_path = manifest_path.parent / "qa-report.json"
    if not qa_path.exists():
        raise SystemExit("refusing upload: qa-report.json missing")
    qa = json.loads(qa_path.read_text())
    if not qa.get("passed"):
        raise SystemExit("refusing upload: QA did not pass")
    meta = manifest["youtube_metadata"]
    cmd = [
        sys.executable, str(UPLOADER), manifest["video_path"],
        "--title", meta["title"], "--description", meta["description"],
        "--privacy", privacy, "--tags", ",".join(meta["tags"]), "--category-id", "27",
    ]
    if publish_at:
        cmd += ["--publish-at", publish_at]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-1500:] or p.stdout[-1500:])
    result = json.loads(p.stdout[p.stdout.index("{"):])
    conn = learning_db.connect()
    learning_db.upsert_short(conn, {
        "content_id": manifest["content_id"], "question_id": manifest["question_id"], "format": manifest["format"],
        "subject": manifest["subject"], "grade": manifest["grade"], "topic": manifest["topic"],
        "related_longform": manifest["related_longform"], "production_version": manifest["production_version"],
        "video_path": manifest["video_path"], "youtube_id": result.get("id"),
        "status": f"uploaded-{privacy}" + ("-scheduled" if publish_at else ""),
    })
    learning_db.upsert_video(conn, {
        "video_id": result.get("id"), "production_key": manifest["content_id"], "title": meta["title"],
        "description": meta["description"], "subject": manifest["subject"], "grade": manifest["grade"],
        "topic": manifest["topic"], "duration_s": manifest["duration_s"], "video_type": "short",
    })
    conn.commit(); conn.close()
    out = manifest_path.parent / "upload-result.json"
    out.write_text(json.dumps(result, indent=2))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--human-approved", action="store_true")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    ap.add_argument("--publish-at")
    args = ap.parse_args()
    print(json.dumps(upload_short(args.manifest, args.human_approved, args.privacy, args.publish_at), indent=2))


if __name__ == "__main__":
    main()
