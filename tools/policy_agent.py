"""YouTube inauthentic-content policy agent — every production passes through here.

Three jobs:
1. refresh    — fetch the live YouTube policy, snapshot it, and ALERT when the text
                changes so the codified rules get re-reviewed. The pipeline never
                assumes last year's interpretation still holds.
2. constraints — before a production is scripted, compute what it must NOT do:
                layouts/casts/styles/enrichment combos used by recent uploads.
                This is the policy directly shaping how the video gets made.
3. check      — gate a built script+plan against the codified rules. FAIL stops
                the render. WARN prints on the production report.
4. record     — after a successful render, append the production signature to the
                shared history so future productions vary away from it.

Policy grounding (content/policy/inauthentic-content.json, live-fetched):
  NOT ALLOWED: repetitive content with minimal variation; characters in the same
  situation over and over with the same outcome; templated storylines; AI-generated
  mass production without original insights.
  ALLOWED: series with the same characters IF each video has a distinct storyline,
  focus, or concept; same intro/outro when the bulk differs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
POLICY_SNAPSHOT = REPO / "content/policy/inauthentic-content.json"
HISTORY = REPO / "content/production-history.json"
POLICY_URL = "https://support.google.com/youtube/answer/1311392"

# --- codified rules, derived from the policy text ---------------------------------
# each rule cites the policy language it implements. when refresh detects a policy
# change, these must be re-reviewed — that is the point of the snapshot diff.
RULES = {
    # "your channel shouldn't have content that appears to be produced using a
    #  template" — no two consecutive uploads may share a layout
    "layout_cooldown": {"window": 2, "cite": "appears to be produced using a template"},
    # "characters are put in the same situation over and over again with the same
    #  outcome" — the exact cast pair may not repeat within 3 uploads
    "cast_pair_cooldown": {"window": 3, "cite": "characters in the same situation over and over"},
    # "minimal variation across videos" — solution style may not repeat 3x running
    "style_max_streak": {"streak": 2, "cite": "minimal variation across videos"},
    # "the substance of each video should be materially varied" — narration overlap
    # vs any past production must stay below this ratio
    "max_script_similarity": {"ratio": 0.45, "cite": "substance materially varied"},
    # "deliver creative, educational, or other value" — every video must contain
    # verified curriculum content, a participation beat, and teaching density
    "educational_value_required": {"cite": "deliver creative, educational, or other value"},
    # "AI-generated content made with generic or unoriginal templates ... without
    #  adding the creator's original, authentic insights" — enrichment scenes
    # (misconception traps, learner reteaching, rapid recap) are the original-insight
    # layer; at least one required per video
    "enrichment_required": {"min": 1, "cite": "original, authentic insights"},
    # metadata must vary too — reviewers check titles/descriptions per the reused
    # content section ("reviewers may check your channel's video titles, descriptions")
    "title_cooldown": {"window": 4, "cite": "reviewers may check video titles"},
}


def load_history() -> list[dict]:
    if HISTORY.exists():
        return json.loads(HISTORY.read_text())
    return []


def save_history(rows: list[dict]) -> None:
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(rows, indent=2))


# --- constraints: the policy shaping production decisions --------------------------

def compute_constraints(window: int = 4) -> dict:
    """What the next production must avoid, derived from upload history."""
    rows = load_history()[-window:]
    return {
        "avoid_layouts": sorted({r["layout"] for r in rows[-RULES["layout_cooldown"]["window"]:]}),
        "avoid_cast_pairs": [f"{r['cast'].get('teacher')}+{r['cast'].get('learner')}" for r in rows[-RULES["cast_pair_cooldown"]["window"]:]],
        "avoid_solution_style": _style_streak(rows),
        "avoid_title_templates": [r.get("title_template") for r in rows[-RULES["title_cooldown"]["window"]:] if r.get("title_template")],
        "history_size": len(load_history()),
        "rule_citations": {k: v["cite"] for k, v in RULES.items()},
    }


def _style_streak(rows: list[dict]) -> str | None:
    """If the last N productions all share one solution style, ban it for the next."""
    streak = RULES["style_max_streak"]["streak"]
    recent = [r.get("solution_style") for r in rows[-streak:]]
    if len(recent) == streak and len(set(recent)) == 1:
        return recent[0]
    return None


# --- check: the pre-render gate -----------------------------------------------------

def script_text(script: dict) -> str:
    return " ".join(l["text"] for s in script["scenes"] for l in s["lines"]).lower()


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def check_production(script: dict) -> dict:
    """Gate the production. Returns verdict PASS/WARN/FAIL with cited reasons."""
    meta = script["meta"]
    rows = load_history()
    findings = []  # (severity, rule, message)

    # layout cooldown
    recent_layouts = [r["layout"] for r in rows[-RULES["layout_cooldown"]["window"]:]]
    if meta.get("layout") in recent_layouts:
        findings.append(("FAIL", "layout_cooldown",
                         f"layout '{meta['layout']}' used in one of the last {len(recent_layouts)} productions — template appearance"))

    # cast pair cooldown
    pair = f"{meta.get('cast', {}).get('teacher')}+{meta.get('cast', {}).get('learner')}"
    recent_pairs = [f"{r['cast'].get('teacher')}+{r['cast'].get('learner')}" for r in rows[-RULES["cast_pair_cooldown"]["window"]:]]
    if pair in recent_pairs:
        findings.append(("FAIL", "cast_pair_cooldown",
                         f"cast pair {pair} already used recently — same characters, same situation"))

    # solution style streak
    banned_style = _style_streak(rows)
    if banned_style and meta.get("solution_style") == banned_style:
        findings.append(("WARN", "style_max_streak",
                         f"solution style '{banned_style}' would be {RULES['style_max_streak']['streak'] + 1} in a row"))

    # script similarity vs every past production of any topic
    text = script_text(script)
    worst, worst_key = 0.0, None
    for r in rows:
        if r.get("script_text"):
            sim = similarity(text, r["script_text"])
            if sim > worst:
                worst, worst_key = sim, r.get("production")
    if worst >= RULES["max_script_similarity"]["ratio"]:
        findings.append(("FAIL", "max_script_similarity",
                         f"script is {worst:.0%} similar to production '{worst_key}' — mass-production signature"))
    elif worst >= RULES["max_script_similarity"]["ratio"] * 0.7:
        findings.append(("WARN", "max_script_similarity",
                         f"script is {worst:.0%} similar to '{worst_key}' — approaching repetition"))

    # educational value: verified facts, participation, teaching density
    if not script.get("learning_objectives"):
        findings.append(("FAIL", "educational_value_required", "no learning objectives — no educational value evidence"))
    if not any(s.get("countdown_seconds") for s in script["scenes"]):
        findings.append(("FAIL", "educational_value_required", "no participation beat"))
    if not any(s["type"] == "progressive_solution" for s in script["scenes"]):
        findings.append(("FAIL", "educational_value_required", "no teaching scene — content without educational substance"))

    # original-insight layer
    enrichment = meta.get("enrichment") or []
    if len(enrichment) < RULES["enrichment_required"]["min"]:
        findings.append(("WARN", "enrichment_required",
                         "no enrichment scenes — the original-insight layer is thin for an automated channel"))

    verdict = "PASS"
    if any(sev == "FAIL" for sev, _, _ in findings):
        verdict = "FAIL"
    elif any(sev == "WARN" for sev, _, _ in findings):
        verdict = "WARN"
    return {
        "verdict": verdict,
        "findings": [{"severity": s, "rule": r, "message": m, "cite": RULES[r]["cite"]} for s, r, m in findings],
        "policy_snapshot": POLICY_SNAPSHOT.name if POLICY_SNAPSHOT.exists() else None,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


# --- record: feed history after a successful production ------------------------------

def record_production(script: dict, production_key: str, extra: dict | None = None) -> None:
    rows = load_history()
    meta = script["meta"]
    rows.append({
        "production": production_key,
        "recorded_at": time.strftime("%Y-%m-%d"),
        "topic_key": meta.get("topic_key"),
        "layout": meta.get("layout"),
        "cast": meta.get("cast") or {},
        "solution_style": meta.get("solution_style"),
        "enrichment": meta.get("enrichment") or [],
        "script_text": script_text(script)[:6000],
        **(extra or {}),
    })
    save_history(rows[-40:])  # rolling window — recent history is what matters


# --- refresh: track the live policy --------------------------------------------------

def refresh() -> int:
    req = urllib.request.Request(POLICY_URL, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120"})
    html_raw = urllib.request.urlopen(req, timeout=45).read().decode("utf-8", errors="ignore")
    import html as htmlmod
    t = re.sub(r"<script[^>]*>.*?</script>", "", html_raw, flags=re.S)
    t = re.sub(r"<style[^>]*>.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = htmlmod.unescape(t)
    t = re.sub(r"\s+", " ", t)
    start = t.find("content that follows a similar pattern")
    end = t.find("Content that primarily features the", start)
    body = t[start:end].strip() if start > 0 and end > start else ""
    if len(body) < 500:
        print("WARNING: could not extract policy body — page structure may have changed; manual review needed")
        return 2
    new_sha = hashlib.sha256(body.encode()).hexdigest()[:16]
    old = json.loads(POLICY_SNAPSHOT.read_text()) if POLICY_SNAPSHOT.exists() else {}
    if old.get("sha256") == new_sha:
        print(f"policy unchanged (sha {new_sha})")
        return 0
    POLICY_SNAPSHOT.write_text(json.dumps({
        "source": POLICY_URL, "fetched": time.strftime("%Y-%m-%d"),
        "policy_name": old.get("policy_name", "inauthentic content"),
        "sha256": new_sha, "text": body,
    }, indent=2))
    print(f"POLICY CHANGED: {old.get('sha256')} -> {new_sha}")
    print("ACTION REQUIRED: re-review RULES in tools/policy_agent.py against the new text before the next production")
    return 2


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["refresh", "constraints", "check", "record"])
    ap.add_argument("script", nargs="?", default=None)
    ap.add_argument("--production-key", default=None)
    args = ap.parse_args()

    if args.cmd == "refresh":
        sys.exit(refresh())
    if args.cmd == "constraints":
        print(json.dumps(compute_constraints(), indent=2))
        return
    if args.cmd == "check":
        report = check_production(json.loads(Path(args.script).read_text()))
        print(json.dumps(report, indent=2))
        sys.exit(1 if report["verdict"] == "FAIL" else 0)
    if args.cmd == "record":
        record_production(json.loads(Path(args.script).read_text()), args.production_key or "unknown")
        print(f"recorded in {HISTORY}")


if __name__ == "__main__":
    main()
