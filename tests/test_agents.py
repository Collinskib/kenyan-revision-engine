import copy

from revision_engine.scriptwriter import build_script
from revision_engine.agents.script_critic import critique_script, check_slop, check_bare_option_letters
from revision_engine.agents.script_editor import edit_script, strip_slop
from revision_engine.agents.base import estimate_speech_seconds


def sample_answer():
    return {
        "question_number": 1,
        "question": "Which practice causes soil pollution?",
        "options": {"A": "Use of organic manure", "B": "Use of compost pits", "C": "Use of excessive chemical fertilizers", "D": "Use of kitchen leftovers"},
        "correct_answer": "C",
        "answer_text": "Use of excessive chemical fertilizers",
        "explanation": "Soil pollution happens when harmful substances build up. Too much fertilizer adds salts plants cannot use.",
        "steps": ["Ask which option adds harmful substances.", "Option C, use of excessive chemical fertilizers, is different because salts build up."],
        "exam_tip": "Watch for words like excessive.",
    }


def test_critic_flags_slop():
    sections = [{"id": "hook", "kind": "hook", "text": "Today we deep dive into an exciting journey of soil!"}]
    issues = check_slop(sections)
    assert issues and issues[0].severity == "P1"
    assert "deep dive" in issues[0].detail["phrases"]


def test_critic_flags_bare_letter():
    sections = [{"id": "step-1", "kind": "step", "text": "C is different because salts build up in the soil."}]
    issues = check_bare_option_letters(sections, {"C": "Use of excessive chemical fertilizers"})
    assert issues and issues[0].detail["letter"] == "C"


def test_critic_accepts_restated_letter():
    sections = [{"id": "step-1", "kind": "step", "text": "Option C, use of excessive chemical fertilizers, is different because salts build up."}]
    assert not check_bare_option_letters(sections, {"C": "Use of excessive chemical fertilizers"})


def test_critic_accepts_answer_reveal_format():
    sections = [{"id": "answer", "kind": "answer", "text": "The correct answer is C: Use of excessive chemical fertilizers."}]
    assert not check_bare_option_letters(sections, {"C": "Use of excessive chemical fertilizers"})


def test_critic_flags_cross_section_repetition():
    repeated = "excess fertilizer nutrients and salts can build up"
    sections = [
        {"id": "explain", "kind": "explain", "text": repeated + " in the soil."},
        {"id": "step-1", "kind": "step", "text": "We know " + repeated + " here."},
        {"id": "eliminate-a", "kind": "eliminate", "text": "Remember " + repeated + " as well."},
    ]
    report = critique_script(sections)
    assert any(i.check == "cross_section_repetition" for i in report.issues)


def test_editor_strips_slop():
    text, applied = strip_slop("In conclusion, let us deep dive into soil.")
    assert "deep dive" not in text.lower()
    assert applied


def test_editor_restates_elimination_letter():
    answer = sample_answer()
    sections = build_script("qT", answer)
    for section in sections:
        if section.get("id") == "eliminate":
            section["kind"] = "eliminate"
            section["elimination_letter"] = "A"
            section["text"] = "A can be useful when managed well."
    answer["elimination_steps"] = [{"letter": "A", "text": "A can be useful when managed well.", "display": "x"}]
    sections = build_script("qT", answer)
    report = critique_script(sections, answer)
    sections, result = edit_script(sections, answer, report)
    target = next(s for s in sections if s.get("elimination_letter") == "A")
    assert target["text"].startswith("Option A, use of organic manure,")


def test_editor_shortens_long_hook():
    answer = sample_answer()
    answer["hook"] = "This is a very long hook sentence that keeps going. " * 3
    sections = build_script("qT", answer)
    report = critique_script(sections, answer)
    sections, result = edit_script(sections, answer, report)
    hook = next(s for s in sections if s["kind"] == "hook")
    assert len(hook["text"].split()) <= 20 or result["applied_fixes"]


def test_pacing_estimate():
    assert estimate_speech_seconds("one two three four five six", words_per_second=2.0) == 3.0


def test_clean_script_passes_critic():
    answer = sample_answer()
    sections = build_script("qT", copy.deepcopy(answer))
    report = critique_script(sections, answer)
    assert not any(i.check in {"slop_phrases", "bare_option_letter"} for i in report.issues)
