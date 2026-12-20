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


# --- enrichment scenes --------------------------------------------------------------


def test_enrichment_injected_and_coherent_in_every_layout():
    record, content = load()
    for name in SOLVE_WITH_ME_LAYOUTS:
        script = build_script(record, content, plan_layout(record, content, layout_override=name))
        order = types(script)
        sol = order.index("progressive_solution")
        # at least one enrichment present (content supports all three)
        enrichment = script["meta"]["enrichment"]
        assert len(enrichment) >= 1
        # ordering invariant: recap/trap never before the solution they compress
        for dep in ("rapid_recap", "misconception_trap"):
            if dep in order:
                assert order.index(dep) > sol, f"{name}: {dep} precedes solution"


def test_enrichment_scenes_have_real_content():
    record, content = load()
    plan = plan_layout(record, content, layout_override="tip_early")
    script = build_script(record, content, plan)
    by_type = {s["type"]: s for s in script["scenes"]}
    if "misconception_trap" in by_type:
        trap = by_type["misconception_trap"]
        assert len(trap["lines"]) == 3  # setup, trap, correction
        speakers = [l["speaker"] for l in trap["lines"]]
        assert speakers[1] != speakers[0]  # learner voices the trap
        assert trap["visual"]["kind"] == "misconception_card"
    if "rapid_recap" in by_type:
        assert "lock it in" in by_type["rapid_recap"]["lines"][0]["text"].lower()
    if "learner_explains" in by_type:
        first = by_type["learner_explains"]["lines"][0]
        assert first["speaker"] != "professor_worm"  # learner speaks first


def test_enrichment_gracefully_absent_without_content():
    record, content = load()
    stripped = {k: v for k, v in content.items() if k not in ("misconception_scene", "learner_summary")}
    script = build_script(record, stripped, plan_layout(record, stripped, layout_override="classic"))
    assert "misconception_trap" not in types(script)
    assert "learner_explains" not in types(script)


def test_enrichment_count_varies_across_layouts():
    # not every video may carry all three — that would be a new static template
    record, content = load()
    counts = set()
    for name in SOLVE_WITH_ME_LAYOUTS:
        script = build_script(record, content, plan_layout(record, content, layout_override=name))
        counts.add(len(script["meta"]["enrichment"]))
    assert len(counts) > 1 or max(counts) < 3, "enrichment count never varies — static template risk"


def test_policy_gate_blocks_repeated_layout(tmp_path):
    """the inauthentic-content gate: repeating a recent layout must fail the check"""
    import sys
    sys.path.insert(0, "tools")
    import policy_agent

    script = json.loads((tmp_path / "s.json").read_text()) if (tmp_path / "s.json").exists() else None
    # build a minimal script shape the checker understands
    script = {
        "meta": {"layout": "classic", "cast": {"teacher": "owl", "learner": "goat"}, "solution_style": "cards", "enrichment": ["rapid_recap"]},
        "learning_objectives": ["x"],
        "scenes": [
            {"type": "progressive_solution", "countdown_seconds": 5, "lines": [{"speaker": "owl", "text": "unique teaching text here"}]},
        ],
    }
    # seed history with the same layout+cast
    backup = policy_agent.load_history()
    rows = [{"production": "past", "layout": "classic", "cast": {"teacher": "owl", "learner": "goat"},
             "solution_style": "cards", "enrichment": [], "script_text": "totally different words"}]
    policy_agent.save_history(rows)
    report = policy_agent.check_production(script)
    assert report["verdict"] == "FAIL"
    rules = {f["rule"] for f in report["findings"]}
    assert "layout_cooldown" in rules and "cast_pair_cooldown" in rules
    # restore shared state
    policy_agent.save_history(backup)


def _backup_history(policy_agent):
    return policy_agent.load_history()


def test_policy_constraints_vary_with_history():
    import sys
    sys.path.insert(0, "tools")
    import policy_agent

    backup = policy_agent.load_history()
    policy_agent.save_history([
        {"production": "p1", "layout": "classic", "cast": {"teacher": "owl", "learner": "goat"}, "solution_style": "sketch", "enrichment": [], "script_text": "a"},
        {"production": "p2", "layout": "quiz_first", "cast": {"teacher": "lion", "learner": "chick"}, "solution_style": "sketch", "enrichment": [], "script_text": "b"},
    ])
    c = policy_agent.compute_constraints()
    assert "quiz_first" in c["avoid_layouts"]
    assert c["avoid_solution_style"] == "sketch"  # two in a row — third banned
    policy_agent.save_history(backup)
