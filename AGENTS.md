# Agent notes

## Verification

- Run unit tests: `.venv/bin/pytest -q`
- Run pipeline validation: `.venv/bin/revision-engine validate`
- Build the current sample: `.venv/bin/revision-engine build-sample --question q001`
- Compile check: `.venv/bin/python -m compileall -q src/revision_engine`

## Generated artifacts

- Final sample video: `data/final/q001-grade7-agriculture-revision.mp4`
- QC report: `data/qc/sample-qc-report.json`
- Generated data, source papers, extracted crops, audio, slides, videos, and production databases are intentionally ignored by git.

## Credentials and publishing

- Kaggle authentication is stored outside the repo in `~/.kaggle/access_token`; never copy or commit it.
- YouTube upload/API integration is intentionally not configured yet.
- Videos should remain private/unpublished until human review confirms question rights, answer accuracy, and narration quality.

## Agent-driven production

`revision-engine produce --question q001` runs the autonomous agent loop instead of the linear `build-sample`:

1. **Scriptwriter** drafts the teaching script (deterministic templates today; the Kaggle GPU worker is the future LLM drafting backend).
2. **Script critic** reviews it for AI-slop phrases, bare option-letter references, cross-section repetition, pacing/retention budgets and Grade 7 readability — the measurable feedback patterns from the ChatGPT/Gemini reviews.
3. **Script editor** auto-applies safe fixes (slop stripping, letter restatement, hook shortening, duplicate-sentence removal) and loops back to the critic, max 3 rounds. Judgement-level issues are reported, not guessed at.
4. **Voice agent** synthesizes narration and QC-checks every clip: missing/empty files, words-per-second band, excess silence; retries failures with the fallback voice.
5. **Video agent** renders slides and assembles the video.
6. **Video reviewer** inspects runtime budget, setup/elimination phase lengths, encoding integrity, caption density and visual variety. Content problems route back to the script stage once within budget (max 2 video rounds).
7. **Final gate** runs the existing QC validation and writes `data/qc/<qid>-production-report.json` with the verdict `approved_for_human_review` or `needs_attention`.

All critics are deterministic and free — no paid APIs. The design leaves a plug point where an open-source LLM (Kaggle GPU worker) can later supply judgement-level critique.

Important: TTS audio caching is hash-based on (text, voice, rate) — editing script text automatically invalidates stale audio. Never rely on filename-only caching for generated speech.

## Pixabay API (graphics/illustrations)

- API key stored outside the repo at `~/.pixabay/api_key` (never commit it).
- Image search: `https://pixabay.com/api/?key=KEY&q=QUERY&image_type=illustration&per_page=N`
- Video search: `https://pixabay.com/api/videos/?key=KEY&q=QUERY&per_page=N`
- Verified working 2026-12-14. Intended use: replace/augment PIL-drawn slide illustrations with real topical graphics and short clips for visual variety.

## Pixabay download sizing rule

Never download maximum-quality assets for graphics that appear in a small part of the screen. Match download size to placement size: small inset/illustration -> preview or web-size (<=640px); half-screen -> web-size (640px) or 1280; full-screen background only -> largest needed. This applies to both images and videos (use the smallest video rendition that covers the placement).

## Approved walkthrough format (structured papers) — user-approved 2026-12-14

Use the scene-based v3 format in `src/revision_engine/scenevideo.py` for structured (non-MCQ) papers. This is the default going forward, NOT the MCQ pipeline:

- NO hooks per question — go straight into the content
- Per question, 4-step loop: (1) real paper screenshot read aloud verbatim, (2) amber YOUR TURN attempt banner with rotating prompt variants, (3) teaching split into TWO beats each with a DIFFERENT Pixabay image so no visual stays on screen longer than ~5-7s, (4) answer reveal with question screenshot beside a green answer card
- Question crops: extract per-question regions from source PDF at high zoom, hug content with snug cards (not full-height empty boxes)
- Captions: sentence-level SRT burned in, bottom-safe
- Compile with re-encode concat, never stream copy
- Verify all Pixabay picks by contact sheet BEFORE rendering; replace mismatches

## Sound effects — REQUIRED next production

Add free sound effects (Pixabay SFX or compatible free source) to the walkthrough format: e.g. transition whoosh between beats, subtle ding on answer reveal, countdown tick on attempt segments. Keep them quiet under narration. NOTE: the official Pixabay API covers images/videos — verify whether SFX is API-accessible when implementing; if not, use freesound.org API or manual download, respecting the same licensing. Mixing: overlay at low volume (sidechain or simple amix with volume ducking), never drown the voice.

## Thumbnail generation workflow — user-directed 2026-12-14

NEVER design a thumbnail blind. Always follow this sequence:

### Step 1: Research the niche

Search YouTube for the target niche and collect real view counts:

```
yt-dlp --flat-playlist --print "%(id)s|%(view_count)s|%(title)s" "ytsearch10:<niche query>"
```

Run 2-3 query variants (e.g. "KCSE revision full paper", "CBC grade 8 integrated science revision kenya"). Pick the videos with the highest view counts in the SAME niche — not adjacent ones.

### Step 2: Download and study the winners

```
curl -o <id>.jpg "https://img.youtube.com/vi/<id>/maxresdefault.jpg"   # fall back to hqdefault if small
```

Tile them into a contact sheet and study them visually. Identify the shared patterns: layout, type treatment, color palette, imagery, badges, what the biggest winners have in common vs what the low-view ones do wrong.

### Step 3: Generate

Use `scripts_generate_thumbnail.py` as the starting point. Fonts in `assets/fonts/` (Anton = display, Oswald = secondary). 1280x720 output.

### Rules derived from Kenyan revision winners (verified 2026-12-14)

1. Huge heavy display type IS the thumbnail — Anton with thick black stroke, max 3-5 short lines
2. Yellow/white/green type stack on dark saturated backgrounds (navy/dark green/black) — never pastel, never light bg behind text
3. Authenticity signals win clicks: real paper screenshot in a bordered card, exam-body look — students click what looks like the REAL paper
4. Exam-context badges: term + year, WITH ANSWERS, CBC/KJSEA — specificity beats generic
5. Busy loses — the most cluttered competitor had the fewest views; restraint wins
6. ALWAYS verify legibility at 320px wide (actual YouTube sidebar size) before shipping — if the main lines can't be read at that size, redesign

## Question recreation rule — MANDATORY, user-directed 2026-12-14

Never reproduce source-paper questions verbatim anywhere in the videos — not in narration, not as on-screen screenshots. Source papers are INSPIRATION ONLY:

1. Extract what concept/skill each question tests
2. Rewrite the question completely: fresh wording, fresh surface details (names, objects, numbers, contexts), same underlying skill and difficulty, Kenyan-relatable framing
3. Diagram questions: the extracted diagram image may be kept, but the question text around it must still be rewritten
4. Re-derive answers from the REWRITTEN question — changed surface details can change what is correct
5. Render recreated questions as styled text cards in the brand system; do NOT show verbatim paper crops on screen
6. Thumbnail/marketing copy must not claim "real paper inside" — use practice-paper style framing instead

This applies to all future productions. Rationale: fair use / reproduction rights.

## Production requirements for all future walkthroughs — user-directed 2026-12-14

### 1. Visible 5-second countdown on attempt beats (with sound)

The YOUR TURN attempt segment must include a real visible countdown: numbers 5-4-3-2-1 or a draining timer bar, plus sound effects (tick per second, completion ding). Implementation: render countdown as video overlay frames or animated clip segment; ticks from Pixabay SFX / freesound per the sound-effects rule. The narration prompt leads into it, then the countdown runs with the ticks audible.

### 2. Varied visual structure per question — NOT a fixed template

Do not repeat the identical beat sequence for every question. Vary the structure across the paper, e.g.:
- Layout A: Question Card -> attempt+countdown -> Pixabay teaching x2 -> answer reveal
- Layout B: Question Card -> diagram close-up first -> attempt+countdown -> step-by-step breakdown -> quick recap
- Layout C: Question Card -> attempt+countdown -> answer first -> then teaching reinforcement
Assign layouts deterministically (e.g. rotate or match content type: diagram questions get the diagram-first layout). Purpose: YouTube automated review should see distinct crafted educational value per upload, not a repetitive template; also better retention. Within a layout keep the brand system consistent — variety is structural, not visual chaos.

### 3. Human-sounding pacing in narration

Scripts must read like a sharp tutor, not a wall of text:
- varied sentence lengths (mix short punches with longer explanations)
- natural pauses: write them into the script with explicit pause markers; implement via SSML breaks where edge-tts supports them or by concatenating audio segments with measured silence gaps in assembly
- emphasis on key exam terms (write emphasis into the script; use SSML emphasis or volume/pitch variation where supported)
- no run-on paragraph-length TTS blocks; keep each synthesis chunk short

## Paper dedup registry

`data/papers-registry.json` records every source paper downloaded (url, title, what production used it). BEFORE downloading or producing from any paper, check the registry: never make two videos from the same paper. Update the registry whenever a new paper is downloaded.

## Sound effects resolution — updated 2026-12-14

Pixabay's SFX library has NO usable API (endpoints are login/turnstile-walled; the official API serves only images/videos). Resolution: synthesize countdown/interface sounds with ffmpeg (tick, ding, whoosh in data/sfx/ — generated by one-liners, zero licensing issues). For richer future SFX needs use freesound.org with a registered API key.
