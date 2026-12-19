"""Scene director — decides the structural plan of each video so no two productions
follow the identical template.

Why this exists: the approved walkthrough rules already require varied visual structure
per question inside long-form papers ("YouTube automated review should see distinct
crafted educational value per upload, not a repetitive template; also better retention").
The same applies across format videos: if every solve_with_me upload is
hook -> challenge -> pause -> solution -> tip -> quiz -> recap, the channel becomes
static and predictable.

The director picks a LAYOUT from a per-format library, deterministically seeded by the
topic key (same topic re-renders identically; different topics naturally diverge).
Layouts differ in scene ordering, opening style, participation placement, and pacing
parameters. The creative builders receive the plan and write order-appropriate
narration — never reorder pre-written lines blindly, because lines reference their
position ("Step one...", "Remember...").

A layout is only eligible when the curriculum content satisfies its requirements
(e.g. quiz_first needs knowledge_check content); ineligible layouts fall back to the
format default. The decision and rationale are recorded in script meta for the
feedback loop.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class ScenePlan:
    layout: str
    scene_order: list[str]          # scene types in order; builders map these onto content
    countdown_seconds: int = 5
    cold_open: bool = False         # skip the hook, start with content (walkthrough rule)
    exam_tip_position: str = "after_solution"   # or "before_solution"
    quiz_position: str = "after_tip"            # or "before_teaching" or "end"
    rationale: str = ""
    extra: dict = field(default_factory=dict)


# --- solve_with_me layout library -------------------------------------------------
# Requirements are content keys that must exist for the layout to be eligible.

SOLVE_WITH_ME_LAYOUTS = {
    "classic": {
        "order": ["hook", "challenge", "thinking_pause", "progressive_solution", "exam_tip", "knowledge_check", "recap"],
        "countdown": 5,
        "requires": [],
        "rationale": "canonical teach-then-test arc",
    },
    "cold_open": {
        # walkthrough rule: go straight into the content, hook energy comes from the problem itself
        "order": ["challenge", "thinking_pause", "progressive_solution", "exam_tip", "knowledge_check", "recap"],
        "countdown": 5,
        "requires": [],
        "rationale": "no hook — straight into the problem, retention-first opening",
    },
    "quiz_first": {
        # diagnostic framing: test yourself BEFORE learning, then the teaching lands harder
        "order": ["hook", "knowledge_check", "challenge", "thinking_pause", "progressive_solution", "exam_tip", "recap"],
        "countdown": 6,
        "requires": ["knowledge_check"],
        "quiz_position": "before_teaching",
        "rationale": "prediction-first — viewers commit to an answer before the teaching",
    },
    "tip_early": {
        # the examiner's secret weapon revealed upfront, then applied
        "order": ["hook", "challenge", "exam_tip", "thinking_pause", "progressive_solution", "knowledge_check", "recap"],
        "countdown": 5,
        "requires": [],
        "exam_tip_position": "before_solution",
        "rationale": "tip-first — the shortcut is the hook, the solution proves it",
    },
    "long_pause": {
        # extended struggle time for harder topics, quiz at the very end as a finale
        "order": ["hook", "challenge", "thinking_pause", "progressive_solution", "knowledge_check", "exam_tip", "recap"],
        "countdown": 8,
        "requires": ["knowledge_check"],
        "quiz_position": "end",
        "rationale": "slower pacing — longer attempt window, quiz as the finale before recap",
    },
}

VISUAL_EXPLAINER_LAYOUTS = {
    "classic": {
        "order": ["hook", "concept", "example", "knowledge_check", "recap"],
        "countdown": 5,
        "requires": [],
        "rationale": "concept then example then check",
    },
    "example_first": {
        "order": ["example", "concept", "knowledge_check", "recap"],
        "countdown": 5,
        "requires": [],
        "rationale": "concrete-before-abstract — show the thing, then name it",
    },
}

LAYOUTS = {
    "solve_with_me": SOLVE_WITH_ME_LAYOUTS,
    "visual_explainer": VISUAL_EXPLAINER_LAYOUTS,
}


def _eligible(content: dict, spec: dict) -> bool:
    return all(key in content for key in spec.get("requires", []))


def plan_layout(record: dict, content: dict, layout_override: str | None = None,
                avoid: list[str] | None = None) -> ScenePlan:
    """Pick the structural plan for this production.

    Deterministic per topic_key unless `avoid` excludes the natural pick — then the
    next eligible layout in rotation is used. Pass the layouts of recent productions
    in `avoid` so back-to-back uploads never share a structure.
    """
    fmt = record.get("video_format", "visual_explainer")
    library = LAYOUTS.get(fmt)
    if not library:
        return ScenePlan(layout="default", scene_order=[], rationale="format has no layout library — builder default")

    eligible = [name for name, spec in library.items() if _eligible(content, spec)]
    if not eligible:
        eligible = ["classic"]

    if layout_override:
        if layout_override not in library:
            raise ValueError(f"unknown layout {layout_override!r} for {fmt}; choices: {sorted(library)}")
        if layout_override not in eligible:
            missing = [k for k in library[layout_override].get("requires", []) if k not in content]
            raise ValueError(f"layout {layout_override!r} ineligible — missing content keys: {missing}")
        chosen = layout_override
        reason = "explicit override"
    else:
        seed = int(hashlib.sha256((record.get("topic_key") or record.get("topic") or fmt).encode()).hexdigest()[:8], 16)
        ordered = sorted(eligible, key=lambda n: (n != "classic", n))  # stable, classic first
        idx = seed % len(ordered)
        chosen = ordered[idx]
        reason = f"topic-seeded rotation (index {idx} of {len(ordered)} eligible)"
        if avoid and chosen in avoid and len(ordered) > 1:
            for candidate in ordered:
                if candidate not in avoid:
                    reason = f"avoided recent layouts {avoid}; rotated to next eligible"
                    chosen = candidate
                    break

    spec = library[chosen]
    return ScenePlan(
        layout=chosen,
        scene_order=list(spec["order"]),
        countdown_seconds=spec.get("countdown", 5),
        cold_open="hook" not in spec["order"] and fmt == "solve_with_me",
        exam_tip_position=spec.get("exam_tip_position", "after_solution"),
        quiz_position=spec.get("quiz_position", "after_tip"),
        rationale=f"{chosen}: {spec.get('rationale', '')} — {reason}",
    )
