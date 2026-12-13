"""Script editor agent: applies deterministic fixes for critic findings.

Only safe, mechanical rewrites are auto-applied. Anything requiring real
judgement is left in the report for human review or a future LLM backend.
"""
from __future__ import annotations

import re

from .base import Report
from ..scriptwriter import restate_option_lead

SLOP_REWRITES = [
    (r"\bdeep dive\b", "look closely"),
    (r"\bdive into\b", "go through"),
    (r"\bin conclusion,?\s*", ""),
    (r"\bwithout further ado,?\s*", ""),
    (r"\bstay tuned\b", "keep practising"),
    (r"\bpro tip\b", "exam tip"),
]


def strip_slop(text: str) -> tuple[str, list[str]]:
    applied = []
    for pattern, replacement in SLOP_REWRITES:
        new = re.sub(pattern, replacement, text, flags=re.I)
        if new != text:
            applied.append(pattern)
            text = new
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text, applied


def dedupe_repeated_sentences(sections: list[dict]) -> list[str]:
    """Remove exact duplicate sentences that recur across later sections."""
    seen: set[str] = set()
    removed = []
    for section in sections:
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", section.get("text", "")) if s.strip()]
        if len(sentences) < 2:
            for s in sentences:
                seen.add(s.strip().lower())
            continue
        kept = []
        for sentence in sentences:
            key = sentence.strip().lower()
            if key in seen:
                removed.append({"section": section["id"], "sentence": sentence[:80]})
                continue
            seen.add(key)
            kept.append(sentence)
        if kept and len(kept) != len(sentences):
            section["text"] = " ".join(kept)
    return [r["sentence"] for r in removed]


def edit_script(sections: list[dict], answer: dict, critic_report: Report) -> tuple[list[dict], dict]:
    fixes: list[dict] = []

    for section in sections:
        new_text, applied = strip_slop(section.get("text", ""))
        if applied:
            section["text"] = new_text
            fixes.append({"fix": "strip_slop", "section": section["id"], "patterns": applied})

    options = answer.get("options", {})
    for section in sections:
        if section.get("kind") == "eliminate" and section.get("elimination_letter"):
            new_text = restate_option_lead(section.get("text", ""), section["elimination_letter"], options)
            if new_text != section.get("text"):
                section["text"] = new_text
                fixes.append({"fix": "restate_option_lead", "section": section["id"]})

    hook = next((s for s in sections if s.get("kind") == "hook"), None)
    if hook and len(hook["text"].split()) > 20:
        first = re.split(r"(?<=[.!?])\s+", hook["text"])[0]
        if first and first != hook["text"]:
            hook["text"] = first
            fixes.append({"fix": "shorten_hook", "section": "hook"})

    removed = dedupe_repeated_sentences(sections)
    for sentence in removed:
        fixes.append({"fix": "dedupe_sentence", "sentence": sentence})

    unfixed = [
        issue.as_dict() for issue in critic_report.issues
        if not issue.fixable and issue.severity in {"P0", "P1"}
    ]
    return sections, {"applied_fixes": fixes, "unfixed_issues": unfixed}
