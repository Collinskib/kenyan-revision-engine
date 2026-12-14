from __future__ import annotations

import re


def clean_step(text: str) -> str:
    cleaned = re.sub(r"^\s*(?:step\s+)?\d+[.)-]?\s*", "", str(text), flags=re.I).strip()
    # "Ask:" is a stage direction, not narration - the rhetorical question
    # should be spoken directly.
    return re.sub(r"^ask[:,\s]+", "", cleaned, flags=re.I).strip()


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


TOPIC_KEYWORDS = [
    ("honey", ("honey", "crystalliz", "ripen")),
    ("laundry", ("launder", "washing", "fabric", "clothes", "coloured", "bleach", "detergent")),
    ("cooking", ("roast", "grill", "oven", "cook", "turkey")),
    ("trees", ("tree", "biodiversity", "conservation", "environment")),
    ("terrace", ("terrace", "erosion", "slope", "hill")),
    ("water", ("run-off", "runoff", "water pan", "surface water")),
    ("tools", ("rake", "tool", "gapping", "earthing", "leveling", "levelling")),
    ("pets", ("pet", "animal", "hygiene")),
    ("vegetables", ("vegetable", "vitamin", "nutrient", "carrot", "onion", "tilth", "seed")),
    ("weeds", ("weed", "herbicide", "mulch", "organic farming")),
    ("soil_pollution", ("soil", "fertilizer", "manure", "compost", "tillage")),
]


def visual_kind(answer: dict) -> str:
    text = " ".join([
        answer.get("question", ""),
        answer.get("explanation", ""),
        " ".join(answer.get("options", {}).values()),
    ]).lower()
    scores = {
        topic: sum(text.count(word) for word in keywords)
        for topic, keywords in TOPIC_KEYWORDS
    }
    best = max(scores, key=lambda t: (scores[t], -list(scores).index(t)))
    return best if scores[best] > 0 else "concept"


def explanation_moments(answer: dict) -> list[dict]:
    if answer.get("explanation_moments"):
        return answer["explanation_moments"]
    sentences = split_sentences(answer["explanation"])
    return [
        {
            "title": f"Understand the idea {idx}/{len(sentences)}" if len(sentences) > 1 else "Understand the idea",
            "text": sentence,
            "display": sentence,
            "emphasis": "concept",
        }
        for idx, sentence in enumerate(sentences, start=1)
    ]


def restate_option_lead(text: str, letter: str, options: dict) -> str:
    """Ensure narration never uses a bare option letter without restating its content.

    Learners cannot remember what each letter was, so leading references like
    'C is different because...' become 'Option C, use of excessive chemical
    fertilizers, is different because...'.
    """
    option_text = options.get(letter, "")
    if not letter or not option_text or text.lower().startswith("option "):
        return text
    if re.match(rf"^{re.escape(letter)}\b", text):
        rest = text[len(letter):].lstrip()
        embedded = option_text[0].lower() + option_text[1:]
        return f"Option {letter}, {embedded}, {rest}"
    return text


ATTEMPT_PROMPTS = [
    "Choose A, B, C or D. Your ten seconds start now.",
    "Lock in your answer. Ten seconds, starting now.",
    "What is your answer? You have ten seconds.",
    "Make your choice. Your ten seconds begin now.",
    "Pick A, B, C or D. The clock starts now.",
    "Your turn to answer. Ten seconds on the clock.",
    "Go ahead, choose your answer. Ten seconds only.",
    "Time to decide. Your ten seconds start now.",
]


def attempt_prompt(question_number: int) -> str:
    """Rotate attempt phrasing per question so the full-paper compilation
    does not repeat the exact same instruction twenty times."""
    return ATTEMPT_PROMPTS[(question_number - 1) % len(ATTEMPT_PROMPTS)]


def build_script(question_id: str, answer: dict) -> list[dict]:
    options_text = "\n".join(f"{letter}. {text}" for letter, text in answer["options"].items())
    correct_letter = answer["correct_answer"]
    notes = answer.get("wrong_option_notes", {})
    wrong = []
    for letter, text in answer["options"].items():
        if letter != correct_letter:
            wrong.append(notes.get(letter, f"{letter} is not the best choice: {text}."))

    raw_steps = [clean_step(step) for step in answer["steps"] if clean_step(step)]
    sections = [
        {
            "id": "hook",
            "kind": "hook",
            "title": "Can you solve it?",
            "text": answer.get("hook", "Can you solve this Grade 7 Agriculture question? Choose your answer before the explanation begins."),
        },
        {
            "id": "question",
            "kind": "question",
            "title": "Read the complete question",
            "text": f"Question {answer.get('question_number', 1)}. {answer['question']}",
        },
        {
            "id": "options",
            "kind": "options",
            "title": "Examine the options",
            "text": answer.get("options_narration", "Read all four options carefully. Then choose the best answer."),
            "options": answer["options"],
        },
        {
            "id": "attempt",
            "kind": "attempt",
            "title": "Your turn",
            "text": attempt_prompt(answer.get("question_number", 1)),
            "min_duration": 10.0,
        },
    ]

    moments = explanation_moments(answer)
    for idx, moment in enumerate(moments, start=1):
        sections.append({
            "id": "explain" if idx == 1 else f"explain-{idx}",
            "kind": "explain",
            "title": moment.get("title", f"Understand the idea {idx}/{len(moments)}"),
            "text": moment.get("text", ""),
            "display": moment.get("display", moment.get("text", "")),
            "visual": visual_kind(answer),
            "emphasis": moment.get("emphasis", "concept"),
            "explanation_index": idx,
            "explanation_total": len(moments),
        })

    step_displays = answer.get("step_display", [])
    for idx, step in enumerate(raw_steps, start=1):
        sections.append({
            "id": f"step-{idx}",
            "kind": "step",
            "title": f"Step {idx} of {len(raw_steps)}",
            "text": step,
            "display_text": step_displays[idx - 1] if idx <= len(step_displays) else step,
            "step_index": idx,
            "total_steps": len(raw_steps),
            "all_steps": raw_steps,
            "all_step_displays": step_displays,
            "options": answer["options"],
            "correct_answer": correct_letter,
            "visual": visual_kind(answer),
        })

    elimination_sections = []
    elimination_steps = answer.get("elimination_steps", [])
    if answer.get("elimination_combined"):
        # Shared-rationale elimination: when all wrong options fail for the same
        # reason, one combined beat replaces separate per-letter slides and the
        # summary slide (Gemini review: stretched elimination is a boredom risk).
        items = [
            {"letter": item.get("letter", ""), "display": item.get("display", item.get("text", ""))}
            for item in elimination_steps
        ]
        elimination_sections.append({
            "id": "eliminate",
            "kind": "eliminate",
            "title": "Eliminate the wrong options",
            "text": answer["elimination_combined"],
            "display_text": answer.get("elimination_combined_display", answer["elimination_combined"]),
            "elimination_key": True,
            "elimination_items": items,
            "options": answer["options"],
            "correct_answer": correct_letter,
        })
    elif elimination_steps:
        total_eliminations = len(elimination_steps)
        elimination_items = []
        elimination_letters = [item.get("letter", "") for item in elimination_steps]
        for idx, item in enumerate(elimination_steps, start=1):
            letter = item.get("letter", "")
            elimination_items.append({"letter": letter, "display": item.get("display", item.get("text", ""))})
            elimination_sections.append({
                "id": f"eliminate-{letter.lower() or idx}",
                "kind": "eliminate",
                "title": f"Eliminate option {letter}" if letter else f"Eliminate option {idx}",
                "text": restate_option_lead(item.get("text", ""), letter, answer["options"]),
                "display_text": item.get("display", item.get("text", "")),
                "elimination_letter": letter,
                "elimination_index": idx,
                "elimination_total": total_eliminations,
                "elimination_letters": elimination_letters,
            })
        elimination_sections.append({
            "id": "eliminate-key",
            "kind": "eliminate",
            "title": "Why they are not the best answer",
            "text": answer.get("elimination_key", answer.get("elimination_summary", "\n".join(wrong))),
            "display_text": answer.get("elimination_key_display", answer.get("elimination_key", answer.get("elimination_summary", "\n".join(wrong)))),
            "elimination_key": True,
            "elimination_items": elimination_items,
        })
    else:
        elimination_sections.append({
            "id": "eliminate",
            "kind": "eliminate",
            "title": "Eliminate the wrong options",
            "text": answer.get("elimination_summary", "\n".join(wrong)),
            "display_text": answer.get("elimination_display", answer.get("elimination_summary", "\n".join(wrong))),
        })

    sections.extend(elimination_sections)
    sections.extend([
        {
            "id": "answer",
            "kind": "answer",
            "title": "Correct answer",
            "text": f"The correct answer is {correct_letter}: {answer['answer_text']}.",
            "correct_letter": correct_letter,
            "min_duration": 6.0,
        },
        {
            "id": "tip",
            "kind": "tip",
            "title": "Exam tip",
            "text": answer["exam_tip"],
            "keywords": answer.get("tip_keywords", []),
        },
        {
            "id": "recap",
            "kind": "recap",
            "title": "Quick recap",
            "text": answer.get("recap", f"Remember: the correct answer is {correct_letter}: {answer['answer_text']}. Watch for {answer.get('key_phrase', 'the key words in the question')}."),
            "next_teaser": answer.get("next_teaser"),
            "bullets": answer.get("recap_bullets", [
                f"The correct answer is {correct_letter}: {answer['answer_text']}.",
                f"Watch for {answer.get('key_phrase', 'the key words in the question')}.",
            ]),
        },
    ])
    return sections
