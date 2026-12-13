import json
from pathlib import Path

from revision_engine.db import connect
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
