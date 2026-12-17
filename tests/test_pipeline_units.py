import json
from pathlib import Path

from revision_engine.db import connect
from revision_engine import scenevideo
from revision_engine.scriptwriter import build_script
from revision_engine.video import split_sentences, srt_timestamp


def synthetic_answer():
    root = Path(__file__).resolve().parents[1]
    return json.loads((root / "tests/fixtures/synthetic_answer_key.json").read_text())["questions"]["q001"]


def test_script_teaches_before_revealing_answer():
    sections = build_script("q001", synthetic_answer())
    ids = [s["id"] for s in sections]
    step_ids = [s["id"] for s in sections if s["kind"] == "step"]
    assert step_ids
    assert ids.index(step_ids[-1]) < ids.index("answer")
    assert ids.index("explain") < ids.index("answer")
    assert "attempt" in ids
    assert sections[ids.index("attempt")]["min_duration"] >= 8


def test_caption_sentence_splitting_preserves_options():
    text = "Question one.\nA. First option\nB. Second option"
    assert split_sentences(text) == ["Question one.", "A. First option", "B. Second option"]
    assert srt_timestamp(1.5) == "00:00:01,500"


def test_sqlite_schema_can_be_created(tmp_path):
    conn = connect(tmp_path / "production.sqlite")
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"papers", "questions", "artifacts", "quality_checks", "approvals", "publications"}.issubset(tables)
    conn.close()


def test_scene_clip_cache_detects_beat_changes(tmp_path):
    clip = tmp_path / "01-q01-read.mp4"
    clip.write_bytes(b"video")
    beat = {"id": "q01-read", "narration": "Question one", "visual": {"kind": "none"}}
    assert scenevideo.clip_cache_valid(clip, beat, "voice")
    scenevideo.write_clip_cache(clip, beat, "voice")
    assert scenevideo.clip_cache_valid(clip, beat, "voice")
    changed = dict(beat, narration="Question one changed")
    assert not scenevideo.clip_cache_valid(clip, changed, "voice")
    assert not scenevideo.clip_cache_valid(clip, beat, "other-voice")


def test_scene_caption_entries_cover_beat_without_overflow():
    narration = "Question 1. || Amina compares two countries. || A. Kenya and Germany. B. Germany and Kenya."
    entries = scenevideo.caption_entries_for_duration(narration, 12.0)
    assert entries
    assert entries[0][0] == 0.0
    assert entries[-1][1] <= 11.95
    assert any("Amina compares" in text for _, _, text in entries)
    assert not any("||" in text for _, _, text in entries)


def test_write_beat_captions_skips_countdown_sfx(tmp_path):
    beat = {"id": "q01-count1", "sfx": "data/sfx/tick-1s.mp3", "overlay": {"kind": "qcount"}}
    assert scenevideo.write_beat_captions(beat, 1.1, tmp_path / "count.srt") is None
