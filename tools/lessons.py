"""Structured defect memory — every production defect becomes a machine-readable lesson.

data/lessons.jsonl: one JSON object per line:
  {id, date, production, stage, type, signature, fix, prevention}

preflight(workdir): read all lessons, print the checklist for THIS production's
formats/stages. The agent must execute the checklist before rendering/uploading.
postmortem(...) is called after each production: appends new defects found.
"""
import json, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "data" / "lessons.jsonl"

def load():
    if not STORE.exists():
        return []
    return [json.loads(l) for l in STORE.read_text().splitlines() if l.strip()]

def add(type_, stage, signature, fix, prevention, production=""):
    lessons = load()
    lid = f"L{len(lessons)+1:03d}"
    entry = {
        "id": lid, "date": str(date.today()), "production": production,
        "stage": stage, "type": type_, "signature": signature,
        "fix": fix, "prevention": prevention,
    }
    STORE.parent.mkdir(exist_ok=True)
    with STORE.open("a") as f:
        f.write(json.dumps(entry) + "\n")
    return lid

def preflight():
    lessons = load()
    if not lessons:
        print("no lessons recorded yet")
        return
    print(f"PREFLIGHT CHECKLIST — {len(lessons)} lessons from past productions:\n")
    by_stage = {}
    for l in lessons:
        by_stage.setdefault(l["stage"], []).append(l)
    for stage, items in by_stage.items():
        print(f"  [{stage}]")
        for l in items:
            print(f"    {l['id']}: BEFORE {stage.upper()} — {l['prevention']}")
            print(f"        (defect was: {l['signature']})")

def seed():
    """Seed with the defects we know about from the first four productions."""
    seeds = [
        ("wrong-image", "image-fetch", "rainbow flag served for 'kenyan flag' query; cartoon served for photo query",
         "manual replacement after contact sheet review",
         "always contact-sheet verify every pixabay image before rendering; prefer 'african/kenya' in queries for local relevance"),
        ("duplicate-image", "image-fetch", "two different queries returned the same stock photo",
         "replaced one with a different hit",
         "check pixabay hit ids for duplicates across all queries in a production; skip used ids"),
        ("letter-imbalance", "script-generation", "kiswahili MCQ answers distributed A:20 B:17 C:11 D:2",
         "shipped (too late); rule added to AGENTS.md",
         "qa_gate.py check_letter_balance — shuffle correct options to ~25% per letter when generating"),
        ("caption-fragment", "captions", "single-letter captions like 'D.' appearing alone on screen",
         "unicode placeholder protection in splitter",
         "qa_gate.py check_captions — scan srt for fragments and || leaks before upload"),
        ("audio-samplerate-mix", "encode", "44100Hz sfx + 24000Hz narration corrupted concat decode",
         "uniform 24kHz mono in encode_beat",
         "never introduce audio sources without forcing -ar 24000 -ac 1 in encode"),
        ("orphan-upload-duplicate", "upload", "network drop after final byte created server-side video; retry made a duplicate",
         "session persistence + position query in uploader",
         "never upload without the resumable-session uploader; check for same-title recent videos when read scope available"),
        ("wrong-intro-count", "script-generation", "intro chip claimed ALL 17 QUESTIONS on a 13-question paper",
         "chip made overlay-driven",
         "never hardcode question counts — derive from the question list"),
        ("marking-scheme-error", "script-generation", "g9 agriculture scheme said croissant but image clearly a baguette",
         "re-derived answer from the image instead of copying scheme",
         "never copy scheme answers blindly — re-derive against the recreated question and any embedded images"),
        ("wrong-narration-language", "tts", "kiswahili needed swahili voice; ZolaNeural fails with close code 1007",
         "use sw-KE-RafikiNeural",
         "test the chosen voice on a sample sentence before committing a production"),
        ("illegible-table", "overlay", "wide logic table unreadable in side-by-side question layout",
         "auto image-below layout for wide images (aspect > 1.6)",
         "test-render one frame of every diagram/table question before the full build"),
        ("stale-timestamps", "publish", "youtube description timestamps were guesses, actual chapters drifted",
         "computed real timestamps post-build; patch blocked by token scope",
         "always compute timestamps from beat durations after build; with analytics-scope token, patch descriptions automatically"),
    ]
    existing = {l["signature"][:40] for l in load()}
    n = 0
    for type_, stage, sig, fix, prev in seeds:
        if sig[:40] not in existing:
            add(type_, stage, sig, fix, prev, production="retrospective-seed")
            n += 1
    print(f"seeded {n} lessons")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "seed":
        seed()
    elif len(sys.argv) > 1 and sys.argv[1] == "preflight":
        preflight()
    else:
        print("usage: lessons.py seed|preflight")
