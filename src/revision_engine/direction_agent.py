"""Animation direction agent — issues creative direction BEFORE any render happens.

Encodes the principles from the ChatGPT animation consultation (saved in data/):
the difference between an animated slideshow and a 2D animated lesson is continuous
visual action, physical reactions, visual storytelling, and animation that
communicates the lesson itself. This agent reads the planned production and emits
a direction brief: per-scene character acting, transition choices, sound events,
math-visual choices and composition variety — the same decisions a human animation
director would make in a pre-production meeting.

Every directive is tagged "implemented" or "planned" depending on what the renderer
actually supports today, so the brief doubles as the animation roadmap. As renderer
capabilities grow, directives flip to implemented without changing this agent's logic.

Deterministic per production (seeded like everything else) — same inputs, same direction.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


# --- character acting vocabulary ---------------------------------------------------
# scene type -> per-character acting direction. gaze targets are object ids the
# renderer knows (countdown, board, question_card, quiz, answer, partner).
CHARACTER_DIRECTION = {
    "hook": {
        "teacher": {"action": "explaining", "expression": "confident", "gaze": "question_card"},
        "learner": {"action": "listening", "expression": "curious", "gaze": "question_card"},
    },
    "challenge": {
        "teacher": {"action": "explaining", "expression": "confident", "gaze": "question_card"},
        "learner": {"action": "listening", "expression": "curious", "gaze": "question_card"},
    },
    "thinking_pause": {
        "teacher": {"action": "listening", "expression": "encouraging", "gaze": "partner"},
        "learner": {"action": "thinking", "expression": "puzzled", "gaze": "countdown"},
    },
    "progressive_solution": {
        "teacher": {"action": "explaining", "expression": "confident", "gaze": "board"},
        "learner": {"action": "listening", "expression": "attentive", "gaze": "board"},
    },
    "exam_tip": {
        "teacher": {"action": "explaining", "expression": "confident", "gaze": "question_card"},
        "learner": {"action": "listening", "expression": "attentive", "gaze": "question_card"},
    },
    "knowledge_check": {
        "teacher": {"action": "listening", "expression": "encouraging", "gaze": "partner"},
        "learner": {"action": "thinking", "expression": "puzzled", "gaze": "quiz"},
    },
    "misconception_trap": {
        "teacher": {"action": "explaining", "expression": "knowing", "gaze": "partner"},
        "learner": {"action": "confused", "expression": "puzzled", "gaze": "question_card"},
    },
    "rapid_recap": {
        "teacher": {"action": "explaining", "expression": "energetic", "gaze": "board"},
        "learner": {"action": "listening", "expression": "attentive", "gaze": "board"},
    },
    "learner_explains": {
        "teacher": {"action": "listening", "expression": "proud", "gaze": "partner"},
        "learner": {"action": "explaining", "expression": "confident", "gaze": "board"},
    },
    "recap": {
        "teacher": {"action": "explaining", "expression": "warm", "gaze": "question_card"},
        "learner": {"action": "celebrating", "expression": "happy", "gaze": "question_card"},
    },
}

# moments inside scenes where acting changes — keyframed reactions.
# These are the "the characters should acknowledge each other" beats.
REACTION_EVENTS = {
    "knowledge_check_reveal": {"character": "learner", "action": "celebrating", "expression": "happy", "gaze": "answer"},
    "misconception_correction": {"character": "learner", "action": "surprised", "expression": "shocked", "gaze": "board"},
    "solution_answer": {"character": "learner", "action": "celebrating", "expression": "happy", "gaze": "answer"},
}

# --- transition visual language ------------------------------------------------------
# consistent mapping per ChatGPT: not random variety, a language
TRANSITION_LANGUAGE = {
    "hook": "pop_burst",                  # questions pop with a burst
    "challenge": "pop_burst",
    "thinking_pause": "spotlight",        # darken, illuminate the task
    "progressive_solution": "environment_transform",  # board transforms the space
    "knowledge_check": "page_turn",       # activities turn like a notebook
    "misconception_trap": "spotlight",
    "exam_tip": "page_turn",
    "rapid_recap": "pop_burst",
    "learner_explains": "character_wipe", # scene changes led by a character
    "recap": "character_wipe",
}

# --- sound vocabulary ------------------------------------------------------------------
# event -> sfx asset (files in remotion/public/audio/format/). implemented = file exists
# and the renderer positions it; planned = direction exists awaiting renderer support.
SFX_REGISTRY = {
    "countdown_tick": {"file": "tick.wav", "implemented": True},
    "countdown_go": {"file": "ding.wav", "implemented": True},
    "pencil_writing": {"file": "pencil-writing.wav", "implemented": False},  # wire in this iteration
    "object_pop": {"file": "pop.wav", "implemented": False},       # synthesize
    "correct_answer": {"file": "success.wav", "implemented": False},  # synthesize
    "celebration_boing": {"file": "boing.wav", "implemented": False},  # synthesize
    "transition_whoosh": {"file": "whoosh.wav", "implemented": False},  # synthesize
    "discovery_chime": {"file": "chime.wav", "implemented": False},  # synthesize
}

# per-scene sound events (beyond countdown ticks, which the renderer already does)
SCENE_SFX = {
    "hook": [{"event": "object_pop", "at": "scene_start"}],
    "challenge": [{"event": "object_pop", "at": "scene_start"}],
    "progressive_solution": [{"event": "pencil_writing", "at": "during_writing"}, {"event": "discovery_chime", "at": "answer"}],
    "knowledge_check": [{"event": "correct_answer", "at": "reveal"}],
    "misconception_trap": [{"event": "discovery_chime", "at": "correction"}],
    "recap": [{"event": "celebration_boing", "at": "scene_start"}],
}

# --- math visuals ----------------------------------------------------------------------
# keyword detection on curriculum content -> which visual vocabulary to use.
MATH_VISUAL_RULES = [
    (["percent", "%"], "percentage_grid", "100-square grid filling to the target percent — concrete before abstract"),
    (["fraction", "over", "numerator"], "fraction_bar", "bar split into equal parts with numerator highlighted"),
    (["money", "ksh", "price", "shilling"], "money_visual", "price tags and money amounts as physical objects"),
    (["length", "measure", "cm", "metre"], "number_line", "number line with animated measurement"),
]

# --- composition variety ----------------------------------------------------------------
# avoids every-scene-centered-card monotony. seeded rotation per production.
COMPOSITIONS = ["center_card", "split_demo", "full_board", "closeup_object", "wide_characters"]


def _seed(*parts: str) -> int:
    return int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:8], 16)


def detect_math_visuals(content: dict) -> list[dict]:
    """Which math-visual vocabulary applies to this content, from curriculum keywords."""
    corpus = json.dumps(content).lower()
    found = []
    for keywords, visual, rationale in MATH_VISUAL_RULES:
        if any(k in corpus for k in keywords):
            found.append({"visual": visual, "rationale": rationale, "implemented": visual == "percentage_grid"})
    return found


def direct(record: dict, content: dict, script: dict) -> dict:
    """Produce the direction brief for a production. Runs after script assembly,
    before audio/rendering — the pre-production meeting."""
    meta = script["meta"]
    seed_key = meta.get("topic_key") or meta.get("topic") or ""
    scenes = script["scenes"]

    # environment: pick a world for the production from topic-context keywords —
    # the anti-void upgrade. scenes take place SOMEWHERE, like real cartoons.
    corpus = json.dumps(content).lower() + json.dumps(record.get("topic", "")).lower()
    if any(k in corpus for k in ("shop", "market", "price", "discount", "money", "shilling", "cost")):
        environment = "market"
    elif any(k in corpus for k in ("farm", "soil", "crop", "plant", "agriculture", "animal")):
        environment = "outdoor"
    else:
        environment = "outdoor"

    # per-scene palette worlds — time-of-day shifts mark the emotional beats
    SCENE_PALETTES = {
        "hook": "morning",
        "knowledge_check": "evening",
        "challenge": "day",
        "thinking_pause": "dusk",
        "progressive_solution": "day",
        "exam_tip": "gold",
        "misconception_trap": "alert",
        "rapid_recap": "morning",
        "learner_explains": "gold",
        "recap": "dusk",
    }

    scene_directions = []
    for i, scene in enumerate(scenes):
        stype = scene["type"]
        characters = CHARACTER_DIRECTION.get(stype, CHARACTER_DIRECTION["recap"])
        transition_in = TRANSITION_LANGUAGE.get(stype, "pop_burst") if i > 0 else None
        sfx = SCENE_SFX.get(stype, [])
        # compositions rotate so consecutive scenes rarely share one framing
        composition = COMPOSITIONS[_seed(seed_key, stype, str(i)) % len(COMPOSITIONS)]
        # board scenes always use the full board composition — the whiteboard IS the stage
        if scene["visual"].get("kind") in ("sketch_steps", "solution_steps"):
            composition = "full_board"
        scene_directions.append({
            "scene_index": i,
            "type": stype,
            "characters": characters,
            "transition_in": transition_in,
            "transition_implemented": transition_in in ("pop_burst", "spotlight", "page_turn", "environment_transform", "character_wipe") if transition_in else None,
            "sfx": [{**s, "implemented": SFX_REGISTRY[s["event"]]["implemented"]} for s in sfx],
            "composition": composition,
            "composition_implemented": composition in ("center_card", "full_board"),
            "palette": SCENE_PALETTES.get(stype, "day"),
        })

    reactions = []
    for stype, key in (("knowledge_check", "knowledge_check_reveal"), ("misconception_trap", "misconception_correction"), ("progressive_solution", "solution_answer")):
        if any(s["type"] == stype for s in scenes):
            reactions.append({"scene_type": stype, **REACTION_EVENTS[key], "implemented": True})

    # closeup camera moments — the camera pushes in on the reacting character at
    # emotional beats, like real cartoons. renderer maps these to zoom windows.
    closeups = []
    for stype, focus in (("knowledge_check", "learner"), ("misconception_trap", "learner"), ("progressive_solution", "learner"), ("learner_explains", "learner")):
        if any(s["type"] == stype for s in scenes):
            closeups.append({"scene_type": stype, "focus": focus, "when": "reaction"})

    # dramatized shopkeeper — whoever the creative engine cast as the third voice
    # (lines whose speaker is neither teacher nor learner). deriving it from the
    # script guarantees the on-screen sprite and the voice are the same character.
    shopkeeper = None
    if environment == "market":
        cast = meta.get("cast") or {}
        mains = {cast.get("teacher"), cast.get("learner")}
        extras = sorted({l["speaker"] for s in scenes for l in s["lines"]} - mains)
        if extras:
            shopkeeper = {"character": extras[0], "scenes": ["hook", "challenge"]}

    # recompute closeups for leaner_explains regardless of reactions

    math_visuals = detect_math_visuals(content)

    # attach the percentage grid to the teaching scene as a timed overlay:
    # it appears during the first step line — the conceptual "X% means X out of 100" beat —
    # so the math is physical before it is symbolic. percent parsed from content.
    import re as _re
    # most-frequent explicit percentage wins — avoids stray numbers like "014" in dates/ids
    pct_hits = _re.findall(r"(?<!\d)(\d{1,2})\s*%", json.dumps(content))
    if pct_hits and any(m["visual"] == "percentage_grid" for m in math_visuals):
        from collections import Counter as _Counter
        pct = max(1, min(100, int(_Counter(pct_hits).most_common(1)[0][0])))
        for sd in scene_directions:
            if sd["type"] == "progressive_solution":
                sd["math_overlay"] = {"visual": "percentage_grid", "percent": pct, "window": "first_line"}

    return {
        "production": meta.get("topic_key"),
        "layout": meta.get("layout"),
        "cast": meta.get("cast"),
        "environment": environment,
        "principles": [
            "continuous visual action, not slides",
            "characters react and acknowledge each other",
            "math is visual before it is textual",
            "transitions are a consistent language, not random variety",
            "sound reinforces every important event",
            "mobile-first: big characters, big numbers, minimal small text",
        ],
        "scenes": scene_directions,
        "reactions": reactions,
        "closeups": closeups,
        "shopkeeper": shopkeeper,
        "math_visuals": math_visuals,
        "sfx_registry": SFX_REGISTRY,
    }


def write_direction(brief: dict, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(brief, indent=2))
    return out


def summarize(brief: dict) -> str:
    lines = [f"DIRECTION BRIEF — {brief['production']} (layout={brief['layout']}, cast={brief['cast']})"]
    implemented = sum(1 for s in brief["scenes"] if s.get("transition_implemented"))
    lines.append(f"  transitions: {implemented}/{len(brief['scenes'])-1} implemented | math visuals: {[m['visual'] for m in brief['math_visuals']]}")
    for s in brief["scenes"]:
        sfx = ",".join(e["event"] for e in s["sfx"]) or "-"
        lines.append(f"  [{s['scene_index']}] {s['type']:20s} transition={str(s['transition_in']):22s} composition={s['composition']:16s} sfx={sfx}")
    return "\n".join(lines)
