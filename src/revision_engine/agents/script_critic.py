"""Script critic agent: deterministic retention, slop and pedagogy checks.

Free and local by design - no paid APIs. These rules encode the feedback
patterns collected from the ChatGPT and Gemini video reviews so the same
critiques never have to be re-requested manually.
"""
from __future__ import annotations

import re

from .base import Issue, Report, estimate_speech_seconds

SLOP_PHRASES = [
    "unlock", "delve", "game-changer", "game changer", "buckle up",
    "like and subscribe", "smash that", "in today's video", "dive into",
    "deep dive", "exciting journey", "in conclusion", "without further ado",
    "super excited", "super important", "jam-packed", "jam packed",
    "stay tuned", "you won't believe", "mind-blowing", "mind blowing",
    "let that sink in", "pro tip", "hack", "secrets",
]

SETUP_KINDS = {"hook", "question", "options"}  # attempt countdown is active learner time, not passive setup
ELIMINATION_KIND_PREFIX = "eliminate"


def normalized_shingles(text: str, size: int = 5) -> set[str]:
    words = re.sub(r"[^a-z0-9 ]", "", text.lower()).split()
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def check_slop(sections: list[dict]) -> list[Issue]:
    issues = []
    for section in sections:
        text = section.get("text", "").lower()
        hits = [phrase for phrase in SLOP_PHRASES if phrase in text]
        if hits:
            issues.append(Issue(
                check="slop_phrases",
                severity="P1",
                message=f"AI-slop phrase(s) in narration: {', '.join(sorted(set(hits)))}",
                section_id=section.get("id"),
                fixable=True,
                detail={"phrases": sorted(set(hits))},
            ))
    return issues


def content_restated_nearby(text: str, pos: int, option_text: str, window: int = 120) -> bool:
    """True if the option content (or its distinctive head words) appears near a letter reference."""
    nearby = text[max(0, pos - window):pos + window].lower()
    words = [w for w in re.sub(r"[^a-z0-9 ]", "", option_text.lower()).split() if len(w) > 2]
    if not words:
        return False
    head = " ".join(words[:3])
    return head in nearby or (len(words) >= 2 and words[0] in nearby and words[-1] in nearby)


def check_bare_option_letters(sections: list[dict], options: dict | None = None) -> list[Issue]:
    """Flag narration that uses a bare option letter without restating content nearby.

    A reference passes when the option's actual content appears close to the
    letter, e.g. 'The correct answer is C: Use of excessive chemical fertilizers.'
    """
    options = options or {}
    issues = []
    for section in sections:
        if section.get("kind") in {"question", "options", "attempt", "hook"}:
            continue
        text = section.get("text", "")
        for match in re.finditer(r"(?<![A-Za-z])([ABCD])(?![A-Za-z.,])", text):
            letter = match.group(1)
            preceding = text[max(0, match.start() - 30):match.start()].lower()
            if "option" in preceding:
                continue
            option_text = options.get(letter, "")
            if option_text and content_restated_nearby(text, match.start(), option_text):
                continue
            if not option_text and not options:
                continue
            issues.append(Issue(
                check="bare_option_letter",
                severity="P1",
                message=f"Narration references bare letter '{letter}' without restating the option content first",
                section_id=section.get("id"),
                fixable=False,
                detail={"letter": letter, "context": text[max(0, match.start() - 40):match.end() + 40]},
            ))
    return issues


def check_cross_section_repetition(sections: list[dict], options: dict | None = None) -> list[Issue]:
    """Flag 5-word shingles spoken in 3+ sections - the exact repetition
    pattern Gemini flagged as a boredom risk. Intentional restatements of
    option content are excluded: repeating what an option says is required,
    repeating the same reasoning is not."""
    owners: dict[str, list[str]] = {}
    for section in sections:
        if section.get("kind") == "attempt":
            continue
        text = section.get("text", "")
        for option_text in (options or {}).values():
            text = re.sub(re.escape(option_text), " ", text, flags=re.I)
            text = re.sub(re.escape(option_text[0].lower() + option_text[1:]), " ", text)
        for shingle in normalized_shingles(text):
            owners.setdefault(shingle, [])
            if section["id"] not in owners[shingle]:
                owners[shingle].append(section["id"])
    issues = []
    seen_pairs = set()
    for shingle, section_ids in owners.items():
        if len(section_ids) >= 3:
            key = tuple(sorted(section_ids))
            if key in seen_pairs:
                continue
            seen_pairs.add(key)
            issues.append(Issue(
                check="cross_section_repetition",
                severity="P1",
                message=f"Phrase spoken in {len(section_ids)} sections: \"{shingle}...\" - learners hear the same idea three times",
                fixable=False,
                detail={"shingle": shingle, "sections": section_ids},
            ))
    return issues


def check_pacing(sections: list[dict]) -> tuple[list[Issue], dict]:
    issues = []
    estimates = {s["id"]: estimate_speech_seconds(s.get("text", "")) for s in sections}
    durations = []
    for section in sections:
        est = max(estimates[section["id"]], float(section.get("min_duration", 0)))
        durations.append({"id": section["id"], "kind": section.get("kind"), "seconds": round(est, 1)})
    total = sum(d["seconds"] for d in durations)
    setup = sum(d["seconds"] for d in durations if d["kind"] in SETUP_KINDS)
    elimination = sum(d["seconds"] for d in durations if str(d["kind"]).startswith(ELIMINATION_KIND_PREFIX))
    if setup > 18:
        issues.append(Issue(
            check="setup_too_long",
            severity="P1",
            message=f"Passive setup (hook + question + options) takes ~{setup:.0f}s before the learner attempt (target <= 18s)",
            fixable=False,
            detail={"setup_seconds": round(setup, 1)},
        ))
    for section in sections:
        if section.get("kind") == "attempt":
            seconds = float(section.get("min_duration", 10))
            if not 8 <= seconds <= 12:
                issues.append(Issue(
                    check="countdown_out_of_band",
                    severity="P1",
                    message=f"Attempt countdown is {seconds:.0f}s - outside the 8-12s band reviewers approved",
                    section_id=section.get("id"),
                    fixable=False,
                ))
    if total > 100:
        issues.append(Issue(
            check="total_too_long",
            severity="P1",
            message=f"Estimated runtime ~{total:.0f}s exceeds the 100s retention ceiling (target 70-90s)",
            fixable=False,
            detail={"total_seconds": round(total, 1)},
        ))
    if elimination > 24:
        issues.append(Issue(
            check="elimination_stretched",
            severity="P1",
            message=f"Elimination sections total ~{elimination:.0f}s - a straightforward elimination feels stretched (target <= 24s)",
            fixable=False,
            detail={"elimination_seconds": round(elimination, 1)},
        ))
    for section, est in zip(sections, durations):
        if section["kind"] in {"step", "explain", "eliminate"} and est["seconds"] > 12:
            issues.append(Issue(
                check="section_too_dense",
                severity="P2",
                message=f"Section '{section['id']}' carries ~{est['seconds']:.0f}s of narration on one visual (target <= 12s)",
                section_id=section["id"],
                fixable=False,
            ))
    metrics = {
        "estimated_total_seconds": round(total, 1),
        "estimated_setup_seconds": round(setup, 1),
        "estimated_elimination_seconds": round(elimination, 1),
        "section_estimates": durations,
    }
    return issues, metrics


def check_readability(sections: list[dict]) -> list[Issue]:
    issues = []
    for section in sections:
        for sentence in re.split(r"(?<=[.!?])\s+", section.get("text", "")):
            words = len(sentence.split())
            if words > 30:
                issues.append(Issue(
                    check="long_sentence",
                    severity="P2",
                    message=f"Sentence has {words} words - hard for a Grade 7 listener to hold in memory",
                    section_id=section.get("id"),
                    fixable=False,
                    detail={"sentence": sentence[:120]},
                ))
    return issues


def critique_script(sections: list[dict], answer: dict | None = None) -> Report:
    issues: list[Issue] = []
    issues.extend(check_slop(sections))
    issues.extend(check_bare_option_letters(sections, (answer or {}).get("options", {})))
    issues.extend(check_cross_section_repetition(sections, (answer or {}).get("options", {})))
    pacing_issues, metrics = check_pacing(sections)
    issues.extend(pacing_issues)
    issues.extend(check_readability(sections))
    passed = not any(issue.severity == "P0" for issue in issues) and not any(
        issue.check in {"slop_phrases", "bare_option_letter"} for issue in issues
    )
    return Report(agent="script_critic", passed=passed, issues=issues, metrics=metrics)
