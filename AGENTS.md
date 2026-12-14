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
