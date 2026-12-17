import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import update_video_chapters


def manifest_fixture():
    scenes = []
    def add(scene_id, start, qn=None, typ="transition"):
        scenes.append({"scene_id": scene_id, "start_s": start, "end_s": start + 5, "question_number": qn, "scene_type": typ})
    add("intro-hook", 0)
    add("intro", 17.9)
    add("sec-a", 27.0)
    add("q01-read", 30.5, 1, "question-presentation")
    add("q05-read", 200.0, 5, "question-presentation")
    add("bonus-read", 590.0, None, "question-presentation")
    add("sec-b", 934.0)
    add("s21-read", 948.0, 21, "question-presentation")
    add("s22-read", 1040.0, 22, "question-presentation")
    add("outro", 1460.0)
    return {"scenes": scenes, "video_id": "vid"}


def test_chapter_candidates_use_real_scene_times_and_minimum_spacing():
    chapters = update_video_chapters.chapter_candidates(manifest_fixture())
    text = update_video_chapters.chapters_text(chapters)
    assert text.startswith("0:00 Start — prediction challenge")
    assert "0:17 Orientation" in text
    assert "0:30 Question 1" in text
    assert "0:27" not in text  # sec-a is too close to question 1 for YouTube chapters
    assert "3:20 Question 5" in text
    starts = [x["start_s"] for x in chapters]
    assert all(b - a >= 10 for a, b in zip(starts, starts[1:]))


def test_replace_chapter_block_preserves_media_credits():
    desc = "Intro text.\n\nCHAPTERS\n0:00 Old\n\nMEDIA CREDITS\nCredits.\n"
    updated = update_video_chapters.replace_chapter_block(desc, "0:00 New\n1:00 Later")
    assert "0:00 New" in updated
    assert "0:00 Old" not in updated
    assert "MEDIA CREDITS\nCredits." in updated


def test_update_local_files_rewrites_metadata_and_chapters(tmp_path):
    work = tmp_path / "data" / "demo"
    work.mkdir(parents=True)
    (work / "upload-metadata.json").write_text(json.dumps({
        "title": "Demo", "description": "Intro.\n\nMEDIA CREDITS\nCredits.\n",
    }))
    desc = update_video_chapters.update_local_files(work, "0:00 Start\n1:00 Question 1")
    assert "CHAPTERS\n0:00 Start" in desc
    assert "MEDIA CREDITS" in desc
    assert (work / "chapters.txt").read_text().startswith("0:00 Start")
