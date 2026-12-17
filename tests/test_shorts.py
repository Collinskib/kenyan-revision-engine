import json
from pathlib import Path

from revision_engine.shorts import (
    FORMAT_NAMES,
    build_script,
    caption_chunks,
    content_key,
    load_answer_bank,
    load_calendar,
    select_question,
    write_captions,
    concise,
)

ROOT = Path(__file__).resolve().parents[1]


def bank():
    return load_answer_bank(ROOT / "data/answers/grade7-agriculture-end-t2-2026.json")


def test_all_five_short_formats_generate_distinct_scripts():
    _paper, questions = bank()
    q = questions[0]
    scripts = [build_script(fmt, q, questions) for fmt in FORMAT_NAMES]
    assert len(scripts) == 5
    assert all(s["sections"] for s in scripts)
    assert len({tuple(x["kind"] for x in s["sections"]) for s in scripts}) >= 4
    for script in scripts:
        assert script["sections"][0]["kind"] == "hook"
        assert len(script["sections"][-1]["text"]) > 20


def test_exam_challenge_preserves_verified_answer_and_options():
    _paper, questions = bank()
    q = questions[0]
    script = build_script("exam_challenge", q, questions)
    assert script["correct_answer"] == q["correct_answer"]
    assert script["answer_text"] == q["options"][q["correct_answer"]]
    assert script["options"] == q["options"]
    assert any(s["kind"] == "countdown" for s in script["sections"])


def test_select_question_uses_content_calendar_to_preclude_duplicates(tmp_path):
    _paper, questions = bank()
    cal = {"covered": {"exam_challenge": [questions[0]["question_id"]]}, "items": []}
    selected = select_question(questions, "exam_challenge", cal)
    assert selected["question_id"] != questions[0]["question_id"]
    assert content_key("exam_challenge", [selected["question_id"]])


def test_caption_chunks_and_timing_fit_inside_segment(tmp_path):
    chunks = caption_chunks("one two three four five six seven eight nine", max_words=4)
    assert chunks == ["one two three four", "five six seven eight", "nine"]
    out = tmp_path / "captions.srt"
    write_captions([{"start": 1.0, "end": 4.0, "duration": 3.0, "caption": "one two three four five six"}], out)
    text = out.read_text()
    assert "00:00:01,000" in text
    assert "-->" in text
    assert "00:00:03,960" in text or "00:00:03,959" in text


def test_learning_db_short_registry_and_relationships(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import learning_db
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    learning_db.upsert_short(conn, {
        "content_id": "c1", "question_id": "q001", "format": "exam_challenge",
        "subject": "agriculture", "grade": "7", "production_version": "v1",
        "video_path": "x.mp4", "status": "produced"
    })
    learning_db.link_short(conn, "c1", "source_question", "q001")
    assert conn.execute("SELECT COUNT(*) FROM shorts_content").fetchone()[0] == 1
    assert conn.execute("SELECT target_id FROM shorts_relationships").fetchone()[0] == "q001"
    conn.close()


def test_research_miner_marks_misconceptions_for_review():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import shorts_research
    rows = shorts_research.mine(ROOT / "data/answers/grade7-agriculture-end-t2-2026.json")
    assert len(rows) == 20
    assert rows[0]["verified_correct_answer"]
    assert rows[0]["misconception_candidates"][0]["review_status"].startswith("candidate-only")


def test_concise_never_cuts_sentence_into_incomplete_fragment():
    text = "Soil pollution happens when substances build up. Pouring fertilizer leaves salts that wash into runoff when rain hits."
    out = concise(text, 100)
    assert out.endswith("build up.") or out == text
    assert not out.endswith("into.")


def test_rapid_fire_separates_questions_from_answer_reveal():
    _paper, questions = bank()
    script = build_script("rapid_fire", questions[0], questions)
    rapid = next(x for x in script["sections"] if x["id"] == "rapid-questions")
    answers = next(x for x in script["sections"] if x["id"] == "rapid-answers")
    assert "Answer:" not in rapid["text"]
    assert "1." in answers["text"] and "2." in answers["text"]
    assert any(x["kind"] == "countdown" for x in script["sections"])
