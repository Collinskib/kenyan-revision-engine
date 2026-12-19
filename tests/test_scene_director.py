"""Scene director: layout eligibility, seeded rotation, order-aware assembly."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.creative import build_script, load_curriculum, load_topic_record  # noqa: E402
from revision_engine.scene_director import SOLVE_WITH_ME_LAYOUTS, plan_layout  # noqa: E402

RECORD = ROOT / "content/topic-records/percentages-g6.json"
CURRICULUM = ROOT / "content/curriculum/percentages-g6.json"


def load():
    return load_topic_record(RECORD), load_curriculum(CURRICULUM)


def types(script):
    return [s["type"] for s in script["scenes"]]


def test_every_layout_builds_a_valid_script():
    record, content = load()
    for name in SOLVE_WITH_ME_LAYOUTS:
        plan = plan_layout(record, content, layout_override=name)
        script = build_script(record, content, plan)  # raises if validation fails
        assert script["meta"]["layout"] == name


def test_cold_open_drops_the_hook():
    record, content = load()
    script = build_script(record, content, plan_layout(record, content, layout_override="cold_open"))
    assert "hook" not in types(script)
    assert types(script)[0] == "challenge"


def test_quiz_first_moves_check_before_teaching_with_framing():
    record, content = load()
    script = build_script(record, content, plan_layout(record, content, layout_override="quiz_first"))
    order = types(script)
    assert order.index("knowledge_check") < order.index("progressive_solution")
    quiz = next(s for s in script["scenes"] if s["type"] == "knowledge_check")
    assert "before i teach" in quiz["lines"][0]["text"].lower()


def test_tip_early_positions_tip_before_solution():
    record, content = load()
    script = build_script(record, content, plan_layout(record, content, layout_override="tip_early"))
    order = types(script)
    assert order.index("exam_tip") < order.index("progressive_solution")


def test_seeded_rotation_is_deterministic():
    record, content = load()
    a = plan_layout(record, content).layout
    b = plan_layout(record, content).layout
    assert a == b


def test_avoid_rotates_away_from_recent_layouts():
    record, content = load()
    natural = plan_layout(record, content).layout
    avoided = plan_layout(record, content, avoid=[natural]).layout
    assert avoided != natural


def test_no_content_scene_is_ever_dropped():
    record, content = load()
    for name in SOLVE_WITH_ME_LAYOUTS:
        script = build_script(record, content, plan_layout(record, content, layout_override=name))
        assert "progressive_solution" in types(script)
        assert "recap" in types(script)
        if "knowledge_check" in content:
            assert "knowledge_check" in types(script)
