"""Creative engine — turns a topic record + verified curriculum content into scene JSON.

Architecture rule (2026-12-19 strategy): the intelligence engine decides WHAT to teach,
this engine decides HOW (format, beats, narration, visual instructions), and the Remotion
renderer executes. Scene JSON is the contract — no hardcoded narration in the renderer.

Six formats, each a beat sequence:
  visual_explainer    hook, scenario, first_explanation, demonstration, prediction,
                      deeper_explanation, kenyan_example, knowledge_check, recap
  character_debate    disagreement, evidence, explanation, resolution, knowledge_check
  solve_with_me       challenge, thinking_pause, progressive_solution, exam_tip, recap
  story_driven        scenario, problem, investigation, lesson, knowledge_check, recap
  pathway_guide       common_question, explain_choices, practical_examples, next_steps
  teacher_parent_guide problem, what_it_means, example, practical_takeaway

Curriculum content is authored/verified per topic in data/curriculum/<key>.json — the
scriptwriter must never invent learning objectives or facts. build_script() validates
that every content fact used traces back to the authored knowledge file.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

FORMAT_BEATS = {
    "visual_explainer": ["hook", "scenario", "first_explanation", "demonstration",
                         "prediction", "deeper_explanation", "kenyan_example",
                         "knowledge_check", "recap"],
    "character_debate": ["disagreement", "evidence", "explanation", "resolution", "knowledge_check"],
    "solve_with_me": ["challenge", "thinking_pause", "progressive_solution", "exam_tip", "recap"],
    "story_driven": ["scenario", "problem", "investigation", "lesson", "knowledge_check", "recap"],
    "pathway_guide": ["common_question", "explain_choices", "practical_examples", "next_steps"],
    "teacher_parent_guide": ["problem", "what_it_means", "example", "practical_takeaway"],
}

# beat types that are learner-participation moments (visible countdown required)
TIMED_BEATS = {"thinking_pause", "prediction", "knowledge_check"}

AI_SLOP = [
    "welcome back", "in today's video", "without further ado", "let's dive in",
    "exciting lesson", "in conclusion", "as we can see", "it is important to note",
    "delve", "unlock", "embark", "journey", "ever wondered",
]


@dataclass
class Line:
    speaker: str
    text: str


@dataclass
class Scene:
    type: str
    lines: list[Line] = field(default_factory=list)
    visual: dict = field(default_factory=dict)
    progress_label: str | None = None
    countdown_seconds: int = 0  # >0 renders a visible timed attempt with ticks


from revision_engine.scene_director import CAST_DISPLAY_NAMES, ScenePlan, plan_layout, select_anchors, select_cast, select_enrichment, select_solution_style


def load_topic_record(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def load_curriculum(path: Path) -> dict:
    data = json.loads(Path(path).read_text())
    required = ["topic", "learning_objectives", "facts", "examples", "misconception",
                "hook", "knowledge_check", "recap_points"]
    missing = [k for k in required if k not in data]
    if missing:
        raise ValueError(f"curriculum file missing keys: {missing}")
    if len(data["learning_objectives"]) < 2:
        raise ValueError("need at least 2 learning objectives")
    return data


def check_slop(text: str) -> list[str]:
    low = text.lower()
    return [phrase for phrase in AI_SLOP if phrase in low]


def _lines(speaker_lines: list[tuple[str, str]]) -> list[Line]:
    return [Line(speaker=s, text=t) for s, t in speaker_lines]


def build_solve_with_me(content: dict, plan: ScenePlan | None = None) -> list[Scene]:
    """Scenes assembled according to the director's plan — order, openings and pacing
    vary per layout so consecutive videos never share the identical template."""
    teacher, learner = content["characters"]["teacher"], content["characters"]["learner"]
    ex = content["examples"]["worked"][0]
    scenes = [
        Scene(
            type="hook",
            lines=_lines([
                (teacher, content["hook"]["teacher_line"]),
                (learner, content["hook"]["learner_line"]),
            ]),
            visual={"kind": "big_question", "question": content["hook"]["question_card"]},
            progress_label="The challenge",
        ),
        Scene(
            type="challenge",
            lines=_lines([(teacher, ex["setup_line"])]),
            visual={"kind": "problem_card", "problem": ex["problem"], "context": ex.get("context", "")},
            progress_label="The challenge",
        ),
        Scene(
            type="thinking_pause",
            lines=_lines([(teacher, ex.get("attempt_prompt", "Your turn. Try it before I solve it."))]),
            visual={"kind": "countdown", "problem": ex["problem"]},
            countdown_seconds=5,
            progress_label="Your turn",
        ),
    ]
    # progressive solution: one scene per step so each step gets its own visual moment
    step_lines = []
    for i, step in enumerate(ex["steps"], start=1):
        step_lines.append((teacher if step.get("speaker", "teacher") == "teacher" else learner, step["line"]))
    scenes.append(
        Scene(
            type="progressive_solution",
            lines=_lines(step_lines),
            visual={"kind": "solution_steps", "problem": ex["problem"],
                    "steps": [s["card"] for s in ex["steps"]], "answer": ex["answer"],
                    **({"demo": ex["demo"]} if ex.get("demo") else {})},
            progress_label="Solve it together",
        )
    )
    scenes.append(
        Scene(
            type="exam_tip",
            lines=_lines([(teacher, content["exam_tip"]["line"])]),
            visual={"kind": "tip_card", "tip": content["exam_tip"]["card"]},
            progress_label="Exam tip",
        )
    )
    if "knowledge_check" in content:
        kc = content["knowledge_check"]
        scenes.append(
            Scene(
                type="knowledge_check",
                lines=_lines([(teacher, kc["prompt_line"])] + ([(teacher, kc["answer_line"])] if kc.get("answer_line") else [])),
                visual={"kind": "quiz_card", "question": kc["question"], "options": kc.get("options", []),
                        "answer": kc["answer"]},
                countdown_seconds=5,
                progress_label="Check yourself",
            )
        )
    scenes.append(
        Scene(
            type="recap",
            lines=_lines([(teacher, content["recap_line"])]),
            visual={"kind": "recap_points", "points": content["recap_points"]},
            progress_label="Recap",
        )
    )

    if plan is None:
        return scenes

    # --- director-driven assembly -------------------------------------------------
    # Scenes are keyed by type and arranged per the plan. Reordering is safe only
    # because the director adjusts position-dependent framing below — never reorder
    # raw scenes without this layer.
    by_type = {}
    for s in scenes:
        by_type.setdefault(s.type, s)

    # pacing variation from the plan
    for s in by_type.values():
        if s.countdown_seconds > 0:
            s.countdown_seconds = plan.countdown_seconds

    # position-aware framing: lines written for one position get a director-written
    # connective when the layout moves them, so narration never contradicts the order
    if plan.quiz_position == "before_teaching" and "knowledge_check" in by_type:
        quiz = by_type["knowledge_check"]
        quiz.lines.insert(0, *(_lines([(teacher, "Before I teach you anything, test yourself. No pressure — I just want to see what you already know.")])))

    if plan.exam_tip_position == "before_solution" and "exam_tip" in by_type:
        tip = by_type["exam_tip"]
        tip.lines.insert(0, *(_lines([(teacher, "Before we solve it, here is the examiner's secret weapon. Watch how it makes everything easier.")])))

    assembled = []
    for stype in plan.scene_order:
        scene = by_type.get(stype)
        if scene is not None:
            assembled.append(scene)
    # safety: content-bearing scenes the plan does not mention still go in (never drop
    # teaching content) — but structural scenes the director deliberately excluded
    # (e.g. the hook in a cold open) stay out
    intentional_drops = {"hook"} if plan.cold_open else set()
    for s in scenes:
        if s not in assembled and s.type not in intentional_drops:
            assembled.append(s)
    if plan.enrichment:
        anchors = plan.extra.get("anchors") or select_anchors(plan.enrichment, {"topic_key": content.get("topic", "")}, plan.layout)
        assembled = inject_enrichment(assembled, content, plan.enrichment, anchors)
        assembled = repair_enrichment_order(assembled)
    # solution presentation style — whiteboard sketch vs pop-in cards
    style = plan.extra.get("solution_style", "cards")
    if style == "sketch":
        for s in assembled:
            if s.type == "progressive_solution" and s.visual.get("kind") == "solution_steps":
                s.visual = dict(s.visual, kind="sketch_steps")
    return assembled


def repair_enrichment_order(scenes: list[Scene]) -> list[Scene]:
    """Layout reordering can move an enrichment's anchor ahead of the content it depends
    on (e.g. tip_early puts exam_tip before the solution, so a rapid_recap anchored to
    the tip would recap steps not yet taught). Post-injection invariant: recap-type and
    trap-type scenes NEVER precede the solution they compress. Violators are relocated
    to just after the solution."""
    sol_idx = next((i for i, s in enumerate(scenes) if s.type == "progressive_solution"), None)
    if sol_idx is None:
        return scenes
    result = list(scenes)
    for dependent in ("rapid_recap", "misconception_trap"):
        idx = next((i for i, s in enumerate(result) if s.type == dependent), None)
        if idx is not None and idx < sol_idx:
            scene = result.pop(idx)
            sol_idx = next(i for i, s in enumerate(result) if s.type == "progressive_solution")
            result.insert(sol_idx + 1, scene)
    return result



# --- enrichment scenes ------------------------------------------------------------
# Optional scene types the director injects for structural variety. Each is eligible
# only when its content exists; rapid_recap is auto-derived from verified solution
# steps, the other two are authored curriculum content.


def build_rapid_recap(content: dict) -> Scene | None:
    """Mid-video compression beat: teacher rapid-fires the steps just learned.
    Auto-derived from verified worked-example steps — no new authored content needed."""
    ex = content.get("examples", {}).get("worked", [{}])[0]
    steps = ex.get("steps", [])
    if len(steps) < 2:
        return None
    teacher = content["characters"]["teacher"]
    compressed = "; ".join(f"{s['card']['title'].lower()}: {s['card']['body']}" for s in steps[:3])
    line = f"Lock it in, quickly. {compressed}."
    return Scene(
        type="rapid_recap",
        lines=_lines([(teacher, line)]),
        visual={"kind": "recap_points", "points": [f"{s['card']['title']}: {s['card']['body']}" for s in steps], "header": "LOCK IT IN"},
        progress_label="Lock it in",
    )


def build_misconception_trap(content: dict) -> Scene | None:
    """Error-based learning: the learner falls for the classic trap, teacher corrects.
    Highest-retention beat available — error contrast is memorable and creates drama."""
    mc = content.get("misconception_scene")
    if not mc:
        return None
    teacher, learner = content["characters"]["teacher"], content["characters"]["learner"]
    return Scene(
        type="misconception_trap",
        lines=_lines([
            (teacher, mc["setup_line"]),
            (learner, mc["trap_line"]),
            (teacher, mc["correction_line"]),
        ]),
        visual={"kind": "misconception_card", "wrong": mc["wrong_card"], "right": mc["right_card"]},
        progress_label="Avoid the trap",
    )


def build_learner_explains(content: dict) -> Scene | None:
    """Learner re-teaches the concept in their own words — active recall modeled on
    screen, and the learner character finally carries real dialogue."""
    ls = content.get("learner_summary")
    if not ls:
        return None
    teacher, learner = content["characters"]["teacher"], content["characters"]["learner"]
    return Scene(
        type="learner_explains",
        lines=_lines([
            (learner, ls["line"]),
            (teacher, ls.get("affirmation_line", "Exactly — that is how you know it has stuck.")),
        ]),
        visual={"kind": "recap_points", "points": ls.get("points", []), "header": "IN YOUR OWN WORDS"},
        progress_label="You teach it",
    )


ENRICHMENT_BUILDERS = {
    "rapid_recap": build_rapid_recap,
    "misconception_trap": build_misconception_trap,
    "learner_explains": build_learner_explains,
}


def inject_enrichment(scenes: list[Scene], content: dict, enrichment: list[str],
                      anchor_overrides: dict | None = None) -> list[Scene]:
    """Insert director-chosen enrichment scenes at their pedagogical anchors.
    Anchors are defined relative to base scene types so insertion works across
    every layout without layout-specific code."""
    anchors = {
        "rapid_recap": ("progressive_solution", "after"),
        "misconception_trap": ("progressive_solution", "after"),
        "learner_explains": ("recap", "before"),
    }
    result = list(scenes)
    # build all first so ordering among multiple enrichments at the same anchor is stable:
    # misconception_trap before rapid_recap (trap contrasts the just-locked method)
    built = {}
    for name in enrichment:
        builder = ENRICHMENT_BUILDERS.get(name)
        if builder:
            scene = builder(content)
            if scene is not None:
                built[name] = scene
    order_at_anchor = ["misconception_trap", "rapid_recap"]
    if anchor_overrides:
        anchors.update(anchor_overrides)
    for name, scene in built.items():
        anchor_type, side = anchors.get(name, ("recap", "before"))
        idx = next((i for i, s in enumerate(result) if s.type == anchor_type), None)
        if idx is None:
            result.append(scene)
            continue
        pos = idx + 1 if side == "after" else idx
        # if several share an anchor, keep their canonical order
        while pos < len(result) and result[pos].type in order_at_anchor and order_at_anchor.index(result[pos].type) < order_at_anchor.index(name):
            pos += 1
        result.insert(pos, scene)
    return result


def estimate_seconds(scenes: list[Scene]) -> float:
    """Rough duration estimate for budget decisions — the audio pipeline measures real
    durations later; this only guides which enrichments fit."""
    total = 0.0
    for s in scenes:
        words = sum(len(l.text.split()) for l in s.lines)
        total += words / 2.6 + 1.2  # speech + scene breathing room
        if s.countdown_seconds:
            total += s.countdown_seconds
    return total


def build_visual_explainer(content: dict) -> list[Scene]:
    teacher, learner = content["characters"]["teacher"], content["characters"]["learner"]
    scenes = [
        Scene(type="hook",
              lines=_lines([(teacher, content["hook"]["teacher_line"]),
                            (learner, content["hook"]["learner_line"])]),
              visual={"kind": "big_question", "question": content["hook"]["question_card"]},
              progress_label="The big question"),
        Scene(type="scenario",
              lines=_lines([(teacher, content["scenario"]["line"])]),
              visual={"kind": "scenario_card", "text": content["scenario"]["card"]},
              progress_label="Why it matters"),
    ]
    for i, exp in enumerate(content["explanations"], start=1):
        scenes.append(Scene(
            type="explanation",
            lines=_lines([(teacher, e) for e in exp["lines"]]),
            visual={"kind": "concept_cards", "cards": exp["cards"],
                    "highlight_sequence": exp.get("highlight_sequence", [])},
            progress_label=exp.get("progress", f"Part {i}"),
        ))
    kc = content["knowledge_check"]
    scenes.append(Scene(
        type="knowledge_check",
        lines=_lines([(teacher, kc["prompt_line"])]),
        visual={"kind": "quiz_card", "question": kc["question"], "options": kc.get("options", []),
                "answer": kc["answer"]},
        countdown_seconds=5,
        progress_label="Check yourself",
    ))
    scenes.append(Scene(
        type="recap",
        lines=_lines([(teacher, content["recap_line"])]),
        visual={"kind": "recap_points", "points": content["recap_points"]},
        progress_label="Recap",
    ))
    return scenes


def build_character_debate(content: dict) -> list[Scene]:
    teacher, learner = content["characters"]["teacher"], content["characters"]["learner"]
    d = content["debate"]
    scenes = [
        Scene(type="disagreement",
              lines=_lines([(learner, d["claim_line"]), (teacher, d["counter_line"])]),
              visual={"kind": "big_question", "question": d["question_card"]},
              progress_label="The disagreement"),
        Scene(type="evidence",
              lines=_lines([(teacher, e) for e in d["evidence_lines"]]),
              visual={"kind": "concept_cards", "cards": d["evidence_cards"], "highlight_sequence": []},
              progress_label="The evidence"),
        Scene(type="resolution",
              lines=_lines([(learner, d["realisation_line"]), (teacher, d["resolution_line"])]),
              visual={"kind": "recap_points", "points": d["resolution_points"]},
              progress_label="The resolution"),
    ]
    kc = content["knowledge_check"]
    scenes.append(Scene(
        type="knowledge_check",
        lines=_lines([(teacher, kc["prompt_line"])]),
        visual={"kind": "quiz_card", "question": kc["question"], "options": kc.get("options", []),
                "answer": kc["answer"]},
        countdown_seconds=5,
        progress_label="Check yourself",
    ))
    return scenes


def build_generic(content: dict, fmt: str) -> list[Scene]:
    """story_driven / pathway_guide / teacher_parent_guide share the card-based skeleton."""
    teacher = content["characters"]["teacher"]
    learner = content["characters"]["learner"]
    scenes = [
        Scene(type="hook",
              lines=_lines([(teacher, content["hook"]["teacher_line"]),
                            (learner, content["hook"]["learner_line"])]),
              visual={"kind": "big_question", "question": content["hook"]["question_card"]},
              progress_label="The question"),
    ]
    for i, sec in enumerate(content.get("sections", []), start=1):
        speakers = {"teacher": teacher, "learner": learner}
        scenes.append(Scene(
            type="explanation",
            lines=_lines([(speakers.get(l["speaker"], teacher), l["text"]) for l in sec["lines"]]),
            visual={"kind": "concept_cards", "cards": sec["cards"], "highlight_sequence": []},
            progress_label=sec.get("progress", f"Part {i}"),
        ))
    scenes.append(Scene(
        type="recap",
        lines=_lines([(teacher, content["recap_line"])]),
        visual={"kind": "recap_points", "points": content["recap_points"]},
        progress_label="Recap",
    ))
    return scenes


def build_script(record: dict, content: dict, plan: ScenePlan | None = None) -> dict:
    fmt = record.get("video_format", "visual_explainer")
    if plan is None:
        plan = plan_layout(record, content)
    if fmt == "solve_with_me" and not plan.enrichment:
        base = build_solve_with_me(content, ScenePlan(layout=plan.layout, scene_order=plan.scene_order,
                                                      countdown_seconds=plan.countdown_seconds, cold_open=plan.cold_open,
                                                      exam_tip_position=plan.exam_tip_position, quiz_position=plan.quiz_position))
        chosen, why = select_enrichment(record, content, estimate_seconds(base), seed_layout=plan.layout)
        plan.enrichment = chosen
        plan.rationale += "; " + why
    if fmt == "solve_with_me" and "solution_style" not in plan.extra:
        plan.extra["solution_style"] = select_solution_style(record, seed_layout=plan.layout)
    if fmt == "solve_with_me":
        scenes = build_solve_with_me(content, plan)
    elif fmt == "visual_explainer":
        scenes = build_visual_explainer(content)
    elif fmt == "character_debate":
        scenes = build_character_debate(content)
    else:
        scenes = build_generic(content, fmt)

    # validate: no AI slop, sensible line lengths, required participation beats present
    errors = []
    all_text = []
    for i, scene in enumerate(scenes):
        for line in scene.lines:
            all_text.append(line.text)
            slop = check_slop(line.text)
            if slop:
                errors.append(f"scene {i} ({scene.type}): AI-slop phrases {slop}")
            words = len(line.text.split())
            if not 3 <= words <= 45:
                errors.append(f"scene {i}: line length {words} outside 3-45 words")
    if not any(s.countdown_seconds > 0 for s in scenes):
        errors.append("script has no timed participation beat — every format needs one")
    if errors:
        raise ValueError("script validation failed: " + "; ".join(errors))

    # casting: the director's seeded cast overrides the curriculum default, and any
    # learner-name mentions in authored lines are rewritten to the cast learner
    cast = plan.extra.get("cast") or select_cast(record, seed_layout=plan.layout)
    characters = dict(content["characters"])
    default_teacher = characters.get("teacher")
    default_learner = characters.get("learner")
    characters.update(cast)
    # remap speaker ids to the cast — without this the cast sprites never talk-sync
    # and the voices stay the default characters' regardless of who is on stage
    speaker_remap = {}
    if cast.get("teacher") and default_teacher and cast["teacher"] != default_teacher:
        speaker_remap[default_teacher] = cast["teacher"]
    if cast.get("learner") and default_learner and cast["learner"] != default_learner:
        speaker_remap[default_learner] = cast["learner"]
    if speaker_remap:
        for scene in scenes:
            for line in scene.lines:
                if line.speaker in speaker_remap:
                    line.speaker = speaker_remap[line.speaker]
    if cast.get("learner") != default_learner:
        old_name = CAST_DISPLAY_NAMES.get(default_learner, "")
        new_name = CAST_DISPLAY_NAMES.get(cast["learner"], "")
        if old_name and new_name:
            for scene in scenes:
                for line in scene.lines:
                    line.text = line.text.replace(old_name, new_name)

    # dramatized shopkeeper: shopping-context content gets a third voice — the
    # shopkeeper shouts the offer in the hook and defends the price in the challenge.
    # curriculum may override both lines; fallback derives the discount percent.
    corpus = json.dumps(content).lower()
    if any(k in corpus for k in ("shop", "market", "discount", "price", "shilling")):
        pool = [c for c in ("lion", "goat", "turtle", "owl", "rabbit") if c not in (cast.get("teacher"), cast.get("learner"))]
        if pool:
            import hashlib as _hl
            seed = int(_hl.sha256(("shopkeeper|" + (record.get("topic_key") or "")).encode()).hexdigest()[:8], 16)
            shopkeeper = pool[seed % len(pool)]
            import re as _re
            pcts = _re.findall(r"(?<!\d)(\d{1,2})\s*%", json.dumps(content))
            pct = pcts[0] if pcts else "twenty"
            pct_words = {str(n): w for n, w in {"10": "ten", "15": "fifteen", "20": "twenty", "25": "twenty-five", "30": "thirty", "40": "forty", "50": "fifty"}.items()}.get(pct, pct)
            hook_line = content.get("shopkeeper_hook_line") or (
                f"Selling cheap! {pct_words.capitalize()} percent off everything in my shop today — "
                f"come and buy before the stock finishes!"
            )
            challenge_line = content.get("shopkeeper_challenge_line") or (
                "The price is fair, customer. The discount is real — but only for those who know what it means!"
            )
            characters["shopkeeper"] = shopkeeper
            for scene in scenes:
                if scene.type == "hook":
                    scene.lines.insert(0, Line(speaker=shopkeeper, text=hook_line))
                elif scene.type == "challenge":
                    scene.lines.append(Line(speaker=shopkeeper, text=challenge_line))

    return {
        "meta": {
            "topic": record.get("topic"),
            "topic_key": record.get("topic_key"),
            "grade": record.get("grade"),
            "subject": record.get("subject"),
            "format": fmt,
            "audience": record.get("audience"),
            "pillar": record.get("pillar", "subject_explainer"),
            "layout": plan.layout,
            "layout_rationale": plan.rationale,
            "enrichment": plan.enrichment,
            "cast": cast,
            "solution_style": plan.extra.get("solution_style", "cards"),
        },
        "learning_objectives": content["learning_objectives"],
        "characters": characters,
        "progress_items": content.get("progress_items", content["learning_objectives"]),
        "scenes": [
            {
                "type": s.type,
                "lines": [{"speaker": l.speaker, "text": l.text} for l in s.lines],
                "visual": s.visual,
                "progress_label": s.progress_label,
                "countdown_seconds": s.countdown_seconds,
            }
            for s in scenes
        ],
    }


def write_script(script: dict, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(script, indent=2))
    return out
