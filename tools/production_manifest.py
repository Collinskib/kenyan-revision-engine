"""Build and persist a timestamped production/scene manifest.

The manifest is the connective tissue between YouTube retention data and
production decisions: every beat gets real encoded start/end timestamps.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import learning_db

ROOT = Path(__file__).resolve().parent.parent


def ffprobe_duration(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)
    ], text=True)
    return float(json.loads(out)["format"]["duration"])


def read_concat(clips_dir):
    concat = clips_dir.parent / "concat.txt"
    files = []
    if concat.exists():
        for line in concat.read_text().splitlines():
            m = re.search(r"file '([^']+)'", line)
            if m:
                files.append(Path(m.group(1)))
    if not files:
        files = sorted(clips_dir.glob("*.mp4"))
    return files


def classify_scene(beat_id, structured_offset=30):
    if m := re.match(r"q(\d+)-(.+)", beat_id):
        qn, kind = int(m.group(1)), m.group(2)
    elif m := re.match(r"s(\d+)-(.+)", beat_id):
        raw_qn = int(m.group(1))
        # Current generators number structured beats with their real question
        # number already (s21, s31, ...). Older scripts used s1, s2, ... for the
        # first structured question, so only add the MCQ offset in that legacy case.
        qn = raw_qn if raw_qn > structured_offset else structured_offset + raw_qn
        kind = m.group(2)
    elif beat_id.startswith("bonus"):
        qn, kind = None, beat_id.replace("bonus-", "bonus-")
    elif beat_id.startswith("checkpoint"):
        qn, kind = None, "checkpoint"
    elif beat_id.startswith("sec-"):
        qn, kind = None, "section-intro"
    elif beat_id in {"intro", "outro"}:
        qn, kind = None, beat_id
    else:
        qn, kind = None, "transition"

    if re.match(r"count\d*$", kind):
        scene_type = "countdown"
    elif kind in {"read", "attempt"}:
        scene_type = "question-presentation"
    elif kind in {"answer", "bonus-answer"}:
        scene_type = "answer-reveal"
    elif kind in {"why", "clue", "teach-a", "teach-b", "bonus-why"}:
        scene_type = "explanation"
    elif kind == "go":
        scene_type = "attempt-transition"
    else:
        scene_type = kind if kind in {"intro", "outro", "checkpoint", "section-intro"} else "transition"
    return qn, scene_type


def intelligence_snapshot(video_type="exam-revision-walkthrough"):
    """Attach the current intelligence guidance to a production manifest.

    This records what guidance was available when the video was produced. It is
    evidence for later analysis, not permission to apply unvalidated ideas.
    """
    path = ROOT / "data" / "youtube-intelligence" / "knowledge" / "production-guidance.json"
    if not path.exists():
        return {"available": False, "automatic_low_risk": [], "experimental_candidates": []}
    try:
        data = json.loads(path.read_text())
        return {
            "available": True,
            "generated_at": data.get("generated_at"),
            "automatic_low_risk": data.get("automatic_low_risk", []),
            "experimental_candidates": data.get("experimental_candidates", [])[:5],
            "one_variable_rule": "at most one active experimental production variable per comparable video",
        }
    except Exception as exc:
        return {"available": False, "error": str(exc)[:200]}


def build(workdir, video_path=None, video_id=None, db_path=None):
    workdir = Path(workdir)
    script_path = workdir / "scenes-script.json"
    script = json.loads(script_path.read_text())
    beats = script["beats"]
    clips_dir = workdir / "clips"
    files = read_concat(clips_dir)
    if len(files) != len(beats):
        raise SystemExit(f"clip count {len(files)} != beat count {len(beats)}")

    with ThreadPoolExecutor(max_workers=8) as ex:
        durations = list(ex.map(ffprobe_duration, files))

    qnums = [int(m.group(1)) for b in beats if (m := re.match(r"q(\d+)-", b["id"]))]
    structured_offset = max(qnums) if qnums else 0
    scenes, cursor = [], 0.0
    for beat, path, dur in zip(beats, files, durations):
        qn, scene_type = classify_scene(beat["id"], structured_offset)
        visual = beat.get("visual") or {}
        overlay = beat.get("overlay") or {}
        scenes.append({
            "scene_id": beat["id"],
            "clip_path": str(path),
            "start_s": round(cursor, 3),
            "end_s": round(cursor + dur, 3),
            "duration_s": round(dur, 3),
            "question_number": qn,
            "scene_type": scene_type,
            "visual_kind": visual.get("kind"),
            "visual_query": visual.get("query"),
            "overlay_kind": overlay.get("kind"),
            "mix_sfx": overlay.get("mix_sfx"),
            "narration_excerpt": (beat.get("narration") or "").replace("||", " ")[:220],
        })
        cursor += dur

    upload_result = workdir / "upload-result.json"
    upload = json.loads(upload_result.read_text()) if upload_result.exists() else {}
    video_id = video_id or upload.get("id") or workdir.name
    if video_path is None:
        candidates = sorted(workdir.glob("*.mp4"))
        video_path = candidates[0] if candidates else None
    duration = ffprobe_duration(video_path) if video_path and Path(video_path).exists() else round(cursor, 3)
    script_hash = hashlib.sha256(script_path.read_bytes()).hexdigest()[:16]
    title = upload.get("title") or script.get("title", workdir.name)
    grade = (re.search(r"grade\s*(\d+)", title, re.I) or re.search(r"grade\s*(\d+)", workdir.name, re.I))
    fast_captioned = (workdir / "beat-captions").exists()
    manifest = {
        "manifest_version": "1.0",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "production_key": workdir.name,
        "video_id": video_id,
        "youtube_url": f"https://youtu.be/{video_id}" if video_id != workdir.name else None,
        "title": title,
        "subject": ("social studies" if "social" in workdir.name.lower() else "pre-technical studies" if "pretech" in workdir.name.lower() else None),
        "grade": grade.group(1) if grade else None,
        "video_type": "exam-revision-walkthrough",
        "duration_s": duration,
        "video_path": str(video_path) if video_path else None,
        "thumbnail_path": (
            str(next(iter(sorted(workdir.glob("*thumbnail*.png"))))) if sorted(workdir.glob("*thumbnail*.png")) else
            str(ROOT / "data/final/grade9-pretech-thumbnail.png") if workdir.name == "g9pretech" and (ROOT / "data/final/grade9-pretech-thumbnail.png").exists() else
            str(ROOT / "data/final/grade8-pretech-thumbnail.png") if workdir.name == "g8pretech" and (ROOT / "data/final/grade8-pretech-thumbnail.png").exists() else
            str(ROOT / "data/final/grade9-social-thumbnail.png") if workdir.name == "g9social" and (ROOT / "data/final/grade9-social-thumbnail.png").exists() else None
        ),
        "production_config": {
            "script_version": script_hash,
            "template_version": "scenevideo-v4-fast-captioned-2026-12-17" if fast_captioned else "scenevideo-v3-interactive-2026-12-16",
            "hook_style": script.get("hook_style", "score-challenge"),
            "question_presentation_style": "rotating-layouts-recreated-question-cards",
            "countdown_duration": 5,
            "answer_reveal_style": "varied-by-layout",
            "explanation_style": "two-beat-visual-teaching-with-examiner-tips",
            "narration_version": script.get("voice", "unknown"),
            "editing_version": "per-beat-caption-burn-stream-copy-v2" if fast_captioned else "caption-burn-during-concat-v1",
            "thumbnail_version": "research-led-v1",
            "intelligence_guidance": intelligence_snapshot(),
            "agent_versions": {
                "scriptwriter": f"deterministic-{workdir.name}-v1",
                "renderer": "scenevideo-v4-per-beat-captions" if fast_captioned else "scenevideo-v3-parallel-prefetch",
                "qa": "qa_gate-2026-12-16"
            }
        },
        "scenes": scenes,
    }
    out = workdir / "production-manifest.json"
    out.write_text(json.dumps(manifest, indent=2))

    conn = learning_db.connect(db_path)
    learning_db.upsert_video(conn, {
        "video_id": video_id,
        "production_key": workdir.name,
        "title": title,
        "description": upload.get("description"),
        "subject": manifest["subject"],
        "grade": manifest["grade"],
        "topic": "end term 2 revision",
        "duration_s": duration,
        "published_at": upload.get("published_at") or upload.get("uploaded_at"),
        "video_type": manifest["video_type"],
        "thumbnail_path": manifest["thumbnail_path"],
    })
    cfg = manifest["production_config"]
    learning_db.upsert_production_version(conn, {
        "video_id": video_id,
        "production_key": workdir.name,
        **{k: cfg.get(k) for k in ["script_version", "template_version", "hook_style", "question_presentation_style", "countdown_duration", "answer_reveal_style", "explanation_style", "narration_version", "editing_version", "thumbnail_version"]},
        "agent_versions_json": json.dumps(cfg["agent_versions"], sort_keys=True),
        "config_json": json.dumps(cfg, sort_keys=True),
    })
    learning_db.replace_scenes(conn, video_id, scenes)
    try:
        import experiments
        manifest["experiment_assignments"] = experiments.auto_assign_video(conn, video_id, cfg)
    except Exception as exc:
        manifest["experiment_assignments"] = [{"error": str(exc)[:200]}]
    conn.commit(); conn.close()
    # Re-write with experiment assignments included; the first write above keeps
    # a useful manifest even if database registration fails.
    out.write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("workdir")
    ap.add_argument("--video")
    ap.add_argument("--video-id")
    ap.add_argument("--db")
    args = ap.parse_args()
    manifest = build(args.workdir, args.video, args.video_id, args.db)
    print(f"wrote {Path(args.workdir)/'production-manifest.json'}: {len(manifest['scenes'])} scenes, video_id={manifest['video_id']}")


if __name__ == "__main__":
    main()
