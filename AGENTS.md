# Agent notes

## Verification

- Run unit tests: `.venv/bin/pytest -q`
- Run pipeline validation: `.venv/bin/revision-engine validate`
- Build the current sample: `.venv/bin/revision-engine build-sample --question q001`
- Compile check: `.venv/bin/python -m compileall -q src/revision_engine`
- Fast scene assembly smoke test: `.venv/bin/python tools/smoke_scene_build.py`

## Generated artifacts

- Final sample video: `data/final/q001-grade7-agriculture-revision.mp4`
- QC report: `data/qc/sample-qc-report.json`
- Generated data, source papers, extracted crops, audio, slides, videos, and production databases are intentionally ignored by git.

## Credentials and publishing

- Kaggle authentication is stored outside the repo in `~/.kaggle/access_token`; never copy or commit it.
- YouTube OAuth client/token files live outside the repo in `/home/collins/Documents/youtube-uploader/`; never copy or commit them. GitHub Actions copies are stored only as private repository secrets.
- Videos should remain private/unpublished until human review confirms question rights, answer accuracy, and narration quality.


## Remote GitHub Actions production — installed 2026-12-17

Use remote rendering when a full long-form production would consume too much local time. Read `REMOTE.md` for the saved operational instructions. The repository is public, so the transfer bundle is encrypted and generated media must never be stored as GitHub artifacts.

1. Prepare the production locally as usual: recreated `scenes-script.json`, reviewed local diagrams/media, generated thumbnail, chapters, and `upload-metadata.json` with title/description/tags/category/privacy/thumbnail path.
2. Export and trigger with `python3 tools/remote_production.py export data/<production>`. The tool creates an AES256-GPG tar bundle containing only inputs (script, local media, needed Pixabay cache files, hash-validated TTS audio cache, SFX, metadata and thumbnail), uploads it as a temporary release asset, and dispatches `.github/workflows/remote-production.yml`.
3. The workflow decrypts the bundle inside the runner, injects private secrets, renders with `tools/parallel_scene_build.py`, runs `tools/qa_gate.py` and an ffmpeg decode check, uploads privately to YouTube, sets the thumbnail, builds the production manifest/postmortem, uploads only a small encrypted JSON/text result bundle, then deletes the encrypted input bundle asset after successful YouTube upload.
4. Collect records with `python3 tools/remote_production.py collect data/<production> --tag <release-tag> --delete-release` after confirming the workflow succeeded. This imports the manifest/scene map into `data/learning.sqlite` and deletes the temporary release/tag.
5. Never use `actions/upload-artifact`, releases, commits, or GitHub-hosted storage for rendered MP4s or thumbnail images. Rendered video stays inside the ephemeral runner and goes directly to YouTube. The result bundle must stay small and metadata-only.
6. Secrets are private GitHub repository secrets: `PIXABAY_API_KEY`, `YOUTUBE_CLIENT_SECRET_JSON`, `YOUTUBE_TOKEN_JSON`, and `PRODUCTION_BUNDLE_KEY`. Never print them in logs or commit them. The local bundle key is `~/.config/revision-youtube-ai/bundle-key`; protect it like a credential.
7. If a workflow fails before upload, the encrypted input bundle may remain for debugging/retry. Delete the temporary release once it is no longer needed. Do not make the repository private just for this workflow; public repositories use free GitHub Actions minutes.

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

Important: TTS audio caching is hash-based on (text, voice, rate) — editing script text automatically invalidates stale audio. Never rely on filename-only caching for generated speech. Scene clip caching must also include the renderer/template version or source hash; after any visual-renderer code edit, verify a freshly rendered frame instead of trusting existing encoded clips.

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
- Captions: sentence-level SRT burned in, bottom-safe; in the fast scene pipeline, burn the matching per-beat captions during beat encoding so final assembly can stream-copy uniform clips instead of re-encoding the whole video a second time
- Compile with stream-copy concat only after validating uniform clip parameters and caption burn-in with `tools/smoke_scene_build.py`; never stream-copy mixed or uncaptioned clips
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

### MCQ option-letter balance

When recreating MCQs, shuffle the correct option position so the answer-letter distribution across the paper is roughly balanced (target ~25% per letter, no letter under 15%). Do not copy the source scheme's letter pattern, and do not let one letter dominate — the 2026-12-15 Kiswahili build shipped A:20 B:17 C:11 D:2, which is a quality defect to avoid in future generators.

## Production requirements for all future walkthroughs — user-directed 2026-12-14

### 1. Visible 5-second countdown on attempt beats (with sound)

The YOUR TURN attempt segment must include a real visible countdown: numbers 5-4-3-2-1 or a draining timer bar, plus sound effects (tick per second, completion ding). Implementation: render countdown as video overlay frames or animated clip segment; ticks from Pixabay SFX / freesound per the sound-effects rule. The narration prompt leads into it, then the countdown runs with the ticks audible.

### 2. Varied visual structure per question — NOT a fixed template

Do not repeat the identical beat sequence for every question. Vary the structure across the paper, e.g.:
- Layout A: Question Card -> attempt+countdown -> Pixabay teaching x2 -> answer reveal
- Layout B: Question Card -> diagram close-up first -> attempt+countdown -> step-by-step breakdown -> quick recap
- Layout C: Question Card -> attempt+countdown -> answer first -> then teaching reinforcement
Assign layouts deterministically (e.g. rotate or match content type: diagram questions get the diagram-first layout). Purpose: YouTube automated review should see distinct crafted educational value per upload, not a repetitive template; also better retention. Within a layout keep the brand system consistent — variety is structural, not visual chaos.

### 3. Countdown pause notice — user-directed 2026-12-17

Every visible answer countdown must include a clear notice such as "PAUSE IF YOU NEED MORE TIME". The countdown is an active-recall prompt, not a hard time constraint. Keep openings concise: hook/prediction first, then only the minimum orientation needed before Question 1.

### 4. Human-sounding pacing in narration

Scripts must read like a sharp tutor, not a wall of text:
- varied sentence lengths (mix short punches with longer explanations)
- natural pauses: write them into the script with explicit pause markers; implement via SSML breaks where edge-tts supports them or by concatenating audio segments with measured silence gaps in assembly
- emphasis on key exam terms (write emphasis into the script; use SSML emphasis or volume/pitch variation where supported)
- no run-on paragraph-length TTS blocks; keep each synthesis chunk short

## Paper dedup registry

`data/papers-registry.json` records every source paper downloaded (url, title, what production used it). BEFORE downloading or producing from any paper, check the registry: never make two videos from the same paper. Update the registry whenever a new paper is downloaded.

## Sound effects resolution — updated 2026-12-14

Pixabay's SFX library has NO usable API (endpoints are login/turnstile-walled; the official API serves only images/videos). Resolution: synthesize countdown/interface sounds with ffmpeg (tick, ding, whoosh in data/sfx/ — generated by one-liners, zero licensing issues). For richer future SFX needs use freesound.org with a registered API key.

## Self-improving production system — installed 2026-12-15

Four permanent tools close the loop. Use them in this order for every production:

1. **PREPRODUCTION: `python3 tools/lessons.py preflight`** — prints the checklist of every past defect's prevention rule, grouped by stage. Read it BEFORE starting any production and obey every applicable line.
2. **PRE-UPLOAD GATE: `python3 tools/qa_gate.py <workdir> <video-path>`** — automated pass/fail checks: MCQ letter balance, caption fragments and `||` leaks, countdown ordering, logic-table answer re-derivation, audio dead-air scan. A BLOCKED result means DO NOT UPLOAD — fix first. Add new checks here whenever a new defect class appears.
3. **POST-PRODUCTION: `python3 tools/postmortem.py data/<dir> --video <final.mp4> --notes "..."`** — writes postmortem.json. Then record EVERY manual intervention you made during the production as a lesson: `python3 -c "import sys; sys.path.insert(0,'tools'); from lessons import add; add(type, stage, signature, fix, prevention, production)"`. Manual interventions are pipeline bugs — no exceptions, no matter how small.
4. **WEEKLY/BIWEEKLY feedback: `python3 tools/analytics_report.py`** — pulls views, average view percentage, CTR per video into data/analytics/. Use it to update format rules with real audience evidence instead of guesses. Compare videos against each other; investigate any video whose retention or CTR diverges from the others.

5. **COMPETITIVE INTELLIGENCE BRIEF: `python3 tools/production_brief.py --video-type longform --production-key <production>`** — mandatory before every long-form production; use `--video-type short` for Shorts. Obey the separation between automatic proven low-risk guidance, the single active controlled experiment, unproven candidates, strategic ideas requiring human approval, and rejected techniques. Apply at most one experimental production variable per comparable video. See `INTELLIGENCE.md`.

6. **INTELLIGENCE REFRESH: `python3 tools/intelligence_cycle.py --max-videos 8`** — run after meaningful analytics checkpoints (24h/7d/28d) and before planning new formats. It refreshes active competitor channels, re-evaluates evidence, reviews experiments, and regenerates production briefs. It must never auto-copy competitor presentation or auto-adopt unproven techniques.

## Closed-loop performance learning — installed 2026-12-16

The production system now has a permanent performance-learning layer in `data/learning.sqlite`. Use it as evidence infrastructure, not as permission to make random format changes.

1. **Production manifest is mandatory.** After final clips exist and after the upload video ID is known, run:
   `python3 tools/production_manifest.py data/<production> --video data/<production>/<final>.mp4`
   This writes `production-manifest.json` and upserts the video, production configuration, and timestamped scene/beat map into `data/learning.sqlite`. Future generators should build this capability into the production command rather than relying on the manual tool.
2. **Analytics snapshots are evidence, not decoration.** Run `python3 tools/analytics_report.py --retention-video <youtube-id>` at meaningful intervals (24h, 7d, 28d). It stores period metrics in `performance_snapshots`, lifetime public counters under explicit `lifetime*` names, and scene-mapped retention points in `retention_segments`. Never fabricate unavailable metrics.
3. **CTR/impressions fallback.** The YouTube Analytics query API currently rejects thumbnail impression/CTR metric names. If those values are needed, download a YouTube Studio CSV and import it with:
   `python3 tools/import_studio_export.py <export.csv> --start <YYYY-MM-DD> --end <YYYY-MM-DD>`
   The import is labeled `youtube_studio_csv`; do not mix it up with API period metrics.
4. **Performance intelligence and weekly learning report.** Run `python3 tools/performance_intelligence.py` for structured findings with evidence/confidence/risks, then `python3 tools/learning_report.py`. It writes `data/analytics/learning-report-<date>.md/.json` and `data/analytics/dashboard.html`. Use the scorecard in preproduction so each video has explicit improvement objectives and quality requirements.
5. **Controlled experiments only.** Use `python3 tools/experiments.py ...` to register hypotheses, assign comparable control/experimental videos, and evaluate evidence. One primary variable per experiment. Do not declare causation from one video or a handful of views; inconclusive results remain inconclusive. Educational accuracy, honest packaging, readability, and curriculum fit outrank watch-time optimization.
6. **Scene-level interpretation is cautious.** A retention spike can mean replay, confusion, or skipping backwards, not necessarily excellence. Inspect the actual scene before proposing a format change.

## YouTube Shorts pipeline — installed 2026-12-16

Use the dedicated vertical pipeline in `src/revision_engine/shorts.py`; do not crop long-form videos. Read `SHORTS.md` before producing Shorts. Required sequence: research/select verified source question -> produce -> inspect frames -> pass `tools/shorts_qa.py` -> human approval -> optional `tools/upload_short.py`. Shorts must remain private unless explicitly approved otherwise. Register metrics through `tools/shorts_analytics.py`; Studio-only feed metrics must be imported via CSV rather than fabricated.

## YouTube API access — upgraded 2026-12-15

token.json now carries FOUR scopes: youtube.upload, youtube.readonly, youtube (full — description/title patches work), yt-analytics.readonly. Both YouTube Data API v3 and YouTube Analytics API are enabled in GCP project ckfilms-yt-upload-2240. Re-consent flow tooling lives in tools/oauth_reconsent.py if scopes ever need expanding again.

## Browser automation capability

Chrome runs with --remote-debugging-port=9222. tools/cdp.py is a working minimal CDP driver (Tab: go/js/shot/close; suppress_origin required for websocket). Use it for any web workflow that needs the user's logged-in sessions (Google, teacher.co.ke, YouTube Studio). Prefer gcloud CLI (authenticated as collinskibowen@gmail.com) over console UI automation when a CLI path exists.

## Interactive revision format — user-directed 2026-12-16

Future walkthroughs are participation challenges, not just papers read aloud. Apply these retention features in a restrained, learning-first way:

1. Open with a concrete score challenge (for example a target score in the quick-fire section) and close with score bands plus a next-paper teaser.
2. Show persistent question progress (`QUESTION n/total`). Add brief checkpoint/score-check beats at sensible milestones; they must be self-reported (`if you have...`) rather than pretending the video knows the learner's score.
3. Keep visible timed attempts with tick audio, but make the countdown visually progressive (bar/segments/ring) and end with a distinct go/reveal cue.
4. Make answer reveals feel like events: a clear correct-letter badge/card, a satisfying quiet cue, then the explanation. Do not add so much animation that it competes with learning.
5. Rotate question experiences across the paper: quick-fire, think-like-an-examiner clue-first, and visual/diagram identification. Variety is structural; the brand system remains consistent.
6. Include occasional surprise bonus challenges where they fit naturally. They must be original recreated questions and clearly labelled as bonus, not confused with source-paper numbering.
7. Explanations must teach reasoning, not just state answers. Add examiner tips for structured questions: mark allocation, exact terminology, complete classification, showing working, and avoiding repeated points.
8. Quality control must include subject accuracy, not only grammar/narration. For MCQs verify that the correct letter really points to the intended correct option after any shuffling. Manually audit changes in facts, examples, sequences, and terminology.
9. For structured multi-part questions, prefer part-by-part attempts/reveals when runtime and complexity allow. If not used, still preserve clear part labels and examiner guidance.
10. Measure these features with YouTube retention/CTR analytics rather than assuming they work. Add effects only where they reinforce anticipation, progress, or comprehension.

## Supplemental media APIs — user-directed 2026-12-16

- Soundza may be used for contextual sound effects. The key lives outside the repo at `~/.soundza/api_key`; never commit or print it. Search once per needed sound, download through the returned `download_url`, save attribution/license metadata under `data/sfx/soundza-attributions.json`, and mix sounds quietly under narration. Use contextual sounds sparingly (for example typing for keyboard beats, hammering for hammer beats); interface/countdown sounds can remain locally synthesized.
- Kroki.io may be used for instructional diagrams when a diagram explains the concept better than stock imagery (for example input-process-output, data-processing cycles, or programming comparisons). Cache generated SVG/PNG assets locally and inspect them before rendering. Do not use diagrams as decoration.

## Character-play revision pipeline — installed 2026-12-18

Use `src/revision_engine/cartoonplay.py` for funny dialogue-driven revision plays with recurring puppet-style characters. This is separate from the paper-walkthrough pipeline. The first approved sample topic is soil erosion.

- Local sample: `.venv/bin/python tools/produce_soil_erosion_sample.py --out data/soil-erosion-play`
- QA gate: `.venv/bin/python tools/qa_character_play.py data/soil-erosion-play`
- Expected local sample output: `data/soil-erosion-play/soil-erosion-revision-play-sample.mp4`
- Remote workflow: `.github/workflows/character-play-production.yml` (`workflow_dispatch`). It renders and validates on the public repository's free GitHub Actions minutes. Rendered MP4s/thumbnails must remain inside the ephemeral runner unless uploaded directly to YouTube as private; never store them as public artifacts.
- Optional Kaggle script generation: set `use_kaggle_script=true`. The worker is `kaggle/script_worker/` and uses Qwen2.5-3B-Instruct to draft validated episode JSON; the renderer still validates the schema and soil curriculum locally before synthesis. The GitHub secret is `KAGGLE_API_TOKEN` (already configured 2026-12-18). Only soil erosion currently has a validated curriculum/QA map. Kaggle metadata must request GPU explicitly with `enable_gpu: "true"` plus `machine_shape: "NvidiaTeslaT4"` (the backend identifier for GPU T4 x2); `enable_gpu` alone can silently run CPU/default shape.
- Character consistency rule: prefer reusable character PNG/puppet layers and programmatic compositing over generating every scene independently. Full AI video generation is experimental, not the default production path.
- Dialogue pacing rule: trim TTS leading/trailing silence before constructing the timeline. Do not accept ~1 second accidental gaps between comic dialogue lines.
- Human review is still mandatory before any private upload is made public.

## Remotion character-play renderer — installed 2026-12-18

- The Remotion project lives in `remotion/`; the current proof composition is `SoilErosionValidation` (21s, 1280x720, 30fps).
- Regenerate renderer inputs before local preview/render: `python3 tools/export_character_sprites.py` and `python3 tools/generate_remotion_validation_audio.py`. Generated `remotion/public/characters/` and `remotion/public/audio/` are intentionally gitignored.
- Remotion verification: `cd remotion && npm run lint`. Preview with `npx remotion studio` and render with `npx remotion render SoilErosionValidation out/soil-erosion-validation.mp4 --license-key=free-license`.
- Heavy MP4 rendering belongs in `.github/workflows/remotion-character-validation.yml` on GitHub Actions, not on the laptop. Do not commit or upload rendered MP4 artifacts; optional review copies go directly to private YouTube.
- Remotion is free only for individuals/organizations up to 3 people; reassess licensing before larger commercial use.
- `remotion.config.ts` deliberately uses webpack (`Config.setRspack(false)`) because npm's optional `@rspack/binding` install is fragile on some networks. Do not switch back without verifying a clean `npm ci` and render locally.

## CBC education-hub intelligence engine — installed 2026-12-19

Strategy source: ChatGPT consultation (visible-CDP session, transcript-driven). The channel expands from exam-revision-only into a broader CBC/CBE educational hub. Architecture rule: **intelligence decides WHAT to teach, the creative engine decides HOW, production just executes** — keep them separate.

### Tools (all use `data/research.sqlite`, independent of learning.sqlite)

1. `tools/outlier_research.py` — yt-dlp YouTube outlier research:
   - `discover` — searches the query library `research-queries.json` (groups: curriculum_subject, notes_resources, learning_difficulties, assessment_exam, parent_teacher, career_pathways) via `ytsearchN:` flat-playlist, commits per query.
   - `enrich` — full metadata per video (views, subs, chapters, tags, description) + snapshots for velocity. Never overwrite stats — snapshots power view-velocity.
   - `score` — composite percentile score: 0.35·P(channel-relative ratio) + 0.25·P(views/sub) + 0.20·P(views/day) + 0.10·P(engagement) + 0.10·Kenya-relevance. >90th percentile = investigate, >95th = production candidate.
   - `transcripts` — pulls auto/creator captions for top outliers. Use them for audience questions/gaps, NEVER to copy scripts.
   - `report` — ranked table + `data/research/outlier-report.json`.
2. `tools/gsc_mining.py` — mwalimuease.com Search Console mining (service account at `~/.config/claude-seo/google-api.json`, read-only, never copy creds into repo): `pull` (paginated, query dimension), `classify` (intent groups, grade, subject, audience), `report` (top queries, high-imp-low-CTR opportunities, demand by subject/audience). Needs PyJWT + cryptography in the venv.
3. `tools/topic_opportunities.py` — cross-references GSC demand with YouTube outlier evidence: T = 0.25·GSC + 0.25·YouTube + 0.15·Freshness + 0.15·Curriculum + 0.10·Kenya + 0.10·Production. Bands: 80+ priority, 65-79 queue, 50-64 research, <50 defer. GSC-strong+YouTube-weak = underserved bonus.
4. `tools/topic_record.py` — generates the topic-record contract JSON in `data/topic-records/`: grade/subject/audience/scores/video_format/format_beats/learning_objectives (empty until curriculum research fills them — scriptwriters must NOT invent them). Six formats: visual_explainer, character_debate, solve_with_me, story_driven, pathway_guide, teacher_parent_guide.
5. `tools/research_cycle.py` — runs the whole pipeline (discover → enrich → score → transcripts → gsc → opportunities → reports). Weekly for the full cycle; enrich/score can run more often.

### Key data caveat (verified 2026-12-19)

mwalimuease GSC demand is overwhelmingly transactional (KJSEA results/placement, ~900k impressions) NOT curriculum-content — the site barely ranks for learning-content queries yet. Treat GSC as one signal, never the sole topic source; maintain an independent curriculum-coverage list so the algorithm doesn't just echo what the site already ranks for.

### ChatGPT consultation channel

ChatGPT is drivable in the user's visible Chrome tab: `tools/chatgpt_driver.py` (ask/read/status) — uses `tools/cdp.py`, NEVER closes the user's tabs (`detach()` not `close()`). The composer is a ProseMirror `.ProseMirror[contenteditable]` div (no `#prompt-textarea` id in the new UI); insert via `document.execCommand('insertText')` after focus, send via `button[data-testid="send-button"]` or aria-label Send. Response completion = stop-button gone + assistant text stable across polls. Full strategy transcript: the consultation covered outlier research, GSC mining, non-boring scripts/Remotion, content pillars, and a 4-week roadmap (weeks 2-4: creative engine, Remotion motion vocabulary, feedback engine — still to implement).

## CBC education-hub format-video pipeline — installed 2026-12-21

The channel pivots from pure revision to a CBC curriculum education hub. Architecture
(research → scripting → rendering) follows the ChatGPT consultation saved in
`data/chatgpt-*` — separate intelligence, creative, and production engines:

1. **Intelligence**: `tools/outlier_research.py` (yt-dlp niche discovery + composite
   outlier scoring), `tools/gsc_mining.py` (mwalimuease Search Console demand),
   `tools/topic_opportunities.py` (cross-referenced topic scoring),
   `tools/topic_record.py` (topic-record contract JSON linking research to scripting).
   `tools/research_cycle.py` runs the whole chain weekly. Data in `data/research.sqlite`.
2. **Creative**: `src/revision_engine/creative.py` — six script-format generators
   (solve_with_me, visual_explainer, pathway_guide, character_debate, story_driven,
   teacher_parent_guide) producing scene JSON. `tools/build_format_script.py` builds a
   production script from topic record + curriculum content.
3. **Production**: GitHub Actions `.github/workflows/format-video-production.yml` —
   audio via `tools/generate_format_audio.py` (measured durations drive scene timing,
   never guess), Remotion renders `remotion/src/FormatVideo.tsx`, QA frames +
   contact sheet, branded thumbnail via `tools/format_thumbnail.py` (same winner
   rules as the thumbnail workflow — the workflow applies to format videos too),
   private YouTube upload with thumbnail set.
4. **Feedback**: `tools/register_format_video.py` registers videos in learning.sqlite
   with format/pillar/audience/topic metadata so analytics can compare formats.

**Scene director** (`src/revision_engine/scene_director.py`) — decides each video's
structural plan so uploads never share one static template. Per-format layout libraries
(solve_with_me: classic / cold_open / quiz_first / tip_early / long_pause) vary scene
ordering, opening style, participation placement and countdown pacing. Selection is
deterministic per topic_key (same topic re-renders identically); pass `--avoid` with
recent productions' layouts so back-to-back uploads diverge, or `--layout` to force one.
The director writes position-aware connective lines when scenes move (e.g. quiz-first
gets a diagnostic framing line) — never reorder raw scenes outside this layer, narration
references position. Layout + rationale are recorded in script meta for the feedback loop;
once analytics accumulate, compare retention/CTR per layout and promote winners.
Tests: `tests/test_scene_director.py`.

**Enrichment scenes** — the director also injects optional scene types so videos gain
variety beyond reordering, seeded per topic+layout with a seeded COUNT (1-3, never all
every time) and seeded positional variants:
- `misconception_trap` — error-based learning: learner falls for the classic trap,
  teacher corrects; red/green MisconceptionCard visual with strike-through reveal.
  Requires authored `misconception_scene` in curriculum content. The wrong card's
  explanatory note is hidden until the correction — never spoil the punchline.
- `rapid_recap` — mid-video compression beat auto-derived from verified solution steps
  (no extra authoring needed).
- `learner_explains` — learner re-teaches in own words (active recall modeled);
  requires authored `learner_summary`.
Injection is budget-aware (target_duration_seconds in the topic record) and a repair
pass guarantees recap/trap scenes never precede the solution they compress — layout
reordering can move their anchors ahead of the teaching. Curriculum content authoring
for new topics MUST include `misconception_scene` and `learner_summary` to unlock all three.

**Character casting + forge** — characters rotate per video like layouts do.
`tools/character_forge.py` builds sprites from OpenMoji SVG art (CC-BY-SA 4.0 —
attribution goes in video descriptions) because pure PIL-drawn characters look
amateurish: downloads the SVG, converts with inkscape, trims/centers, and generates
neutral/talk/blink variants using per-character mouth/eye anchors measured on the
TRIMMED 300px sprite grid (never measure pre-trim — recentering shifts everything).
`face_right: true` mirrors directional animals so they face center stage. Roster:
teachers professor_worm/mama_soil/turtle/lion/owl, learners kuku/beka/goat/rabbit/chick.
The director's `select_cast` seeds a pairing per topic+layout; `--teacher`/`--learner`
CLI flags and workflow inputs override. Authored lines mentioning the default learner's
name are rewritten to the cast learner automatically (Kuku -> Mbuzi etc). Voices are
per-character in CHARACTER_VOICES — same voice may recur across characters of the same
role (they never share a video) but never within one cast. When adding a new character:
register sprite variants + voice + color/label in Characters.tsx + roster entry.

Key rendering rules learned:
- Characters must NOT freeze in one position — `STAGE_DIRECTIONS` in FormatVideo.tsx
  moves them per scene type with eased transitions (user feedback 2026-12-21).
- CountdownRing is position-neutral; callers control placement. In quiz scenes the
  ring sits beside the options grid, never on top of it (lesson: overlap defect in
  the first production shipped to public).
- User's internet is slow: all heavy rendering/uploads run on GitHub Actions, never locally.

## Format-video samples: YouTube upload paused — user-directed 2026-12-19

While the format pipeline is being sharpened, do NOT upload format videos to YouTube. Dispatch `format-video-production.yml` with `upload_youtube=false`; the workflow uploads the MP4 + thumbnail + QA contact sheet + direction.json as run artifacts instead (14-day retention). Download locally with `gh run download <run-id> -n <artifact-name>`. Re-enable uploads only when the user explicitly says to continue. This user direction overrides the older no-artifacts media policy for format-video samples only (not the longform encrypted pipeline).

## Shopkeeper dramatization — installed 2026-12-19

Shopping-context content (shop/market/discount/price keywords) automatically gets a third cast voice: the shopkeeper shouts the offer in the hook and defends the price in the challenge, rendered behind the market-kiosk counter. Curriculum may override the generated lines with `shopkeeper_hook_line` / `shopkeeper_challenge_line` keys. NOTE: cast speaker ids ARE remapped in build_script (fixed 2026-12-19) — lines carry the cast character ids, not the curriculum defaults, so voices and talk-sync follow the cast.

## YouTube inauthentic-content policy agent — installed 2026-12-20, MANDATORY gate

`tools/policy_agent.py` is a hard pre-render gate — every format production passes through it in `tools/build_format_script.py`:

- **refresh**: fetches the live policy (support.google.com/youtube/answer/1311392), snapshots to `content/policy/inauthentic-content.json`, and loudly flags when the text changes — RULES in the agent must then be re-reviewed before trusting the gate. CI runs refresh before every build (non-blocking warning).
- **constraints**: computes what the next video must NOT do from `content/production-history.json` — recent layouts, cast pairs, solution-style streaks. The build auto-extends the director's avoid list with these, so policy directly shapes how videos are made.
- **check**: gates the built script. FAIL stops the render (unless user forced inputs — then recorded as override). Rules, each citing the policy text: no layout repeat within 2 uploads, no cast-pair repeat within 3, no 3x solution-style streak, script similarity vs any past production < 45%, learning objectives + participation + teaching scene required, enrichment (original-insight layer) expected.
- **record**: workflow appends each production's signature to `content/production-history.json` and commits it back ([skip ci]) — the feedback loop that makes consecutive uploads materially varied, which is exactly what the policy demands ("substance of each video should be materially varied"; no "characters in the same situation over and over"; no "appearance of being produced using a template").

Never bypass the gate to mass-produce. If a build FAILs, the correct response is more variation (different topic, cast, layout), not overriding.

## Show-don't-tell demo system — installed 2026-12-20

Objects mentioned in narration must be ANIMATED into view, not just talked about (user-directed, Dr. Binocs standard). Curriculum worked examples may carry a `demo` spec:

```json
"demo": {"type": "float_sink", "actors": [
  {"prop": "stone", "cue_step": 1, "behavior": "sink", "x": 0.32, "size": 90},
  {"prop": "log", "cue_step": 2, "behavior": "float", "x": 0.66, "size": 110}
]}
```

- `cue_step` is the 0-based index into the example's steps — the actor enters when that step's narration line starts
- props are committed OpenMoji PNGs in `remotion/public/props/<prop>.png` (stone, log, ship, metal so far)
- `remotion/src/components/floatdemo.tsx` renders the water tank: sinkers splash/plunge/dim into depth with bubbles, floaters bob at the surface; step cards compress to the left rail automatically
- when authoring science curriculum, ALWAYS consider what physical objects the narration references and demo them — new demo types beyond float_sink need a new renderer component

## Policy-gate dev iteration — added 2026-12-20

Re-rendering the same topic during development WILL fail the policy similarity gate (~84% similar to itself) — correct behavior for real uploads. Use workflow input `force_policy_override=true` for dev iterations; violations are recorded but don't block. Never use force for real uploads.

## Character forge: original four reforged — updated 2026-12-20

All characters now use professional OpenMoji art. `tools/character_forge.py` owns ALL sprite generation for: professor_worm (worm 1FAB1 + drawn face + graduation cap), mama_soil (potted plant 1FAB4), kuku (chicken head 1F414), beka (boy 1F466-1F3FF), turtle, lion, owl, goat, rabbit, chick. Rules:
- `tools/export_character_sprites.py` skips forge-owned characters — never re-add them to its roster
- the format renderer uses standard `<name>-<variant>.png` for every character; kuku's wing/body special-case is gone (legacy kuku-body files remain committed only for the old agriculture composition)
- when adding characters: measure mouth/eye anchors on the trimmed 300px grid (grid helper pattern in the forge), forge, and visually verify talk/blink zoom crops before committing
- faceless base art is fine — small drawn black-dot features on professional art read well; anchors need zoomed-crop verification

## TTS resilience — updated 2026-12-20

edge-tts (Microsoft) hard-blocks both GitHub runner IPs and intermittently residential IPs for hours. The pipeline never blocks on it: `tools/generate_format_audio.py` probes edge once per run and falls back to offline piper TTS (en_GB-alan-medium + per-character pitch/tempo shifts) for the whole video if edge fails — including mid-run failure after a passing probe. Engine never mixes within one video. Force with TTS_ENGINE=edge|piper. The piper model lives in data/tts-models/ (gitignored, actions/cache'd in CI). Committed edge mp3s in remotion/public/audio/format/ are the narration cache — unchanged lines never hit the network.

## Viewer-experience agent — installed 2026-12-20

`tools/viewer_experience_agent.py` guards viewer satisfaction so humans don't have to catch visual defects:

1. **Pre-render geometry pass** (runs in CI before rendering): analyzes stage poses vs caption-band geometry for every scene. Detects `caption_occlusion` (character body inside caption zone) and `bottom_crop` (sprite sinking below frame). Writes `layout-overrides.json` — per-scene-type dx/dy pose deltas the renderer applies automatically (embedded in the format payload at audio-gen time). Verdicts: PASS / FIXABLE (auto-fixed) / NEEDS-HUMAN.
2. **Post-render pixel pass** (`--video <mp4>`): samples real frames with ffmpeg+numpy. Detects `frozen_character` (region diff ~0 across a scene — no bob/pulse/talk motion) and `stagnant_scene` (whole-scene diff below threshold — reads as a static image). Report ships as `viewer-experience-report.json` in the artifact bundle.

Systemic renderer rules the agent's findings produced — do not regress these:
- captions must NOT span the character zone horizontally (narrowed bar)
- idle motion is scale-proportional bob + breathing + rotation sway, phase-offset per character
- crop clamp: max 30px of sprite may sink below frame bottom
- spotlight scenes (thinking_pause, learner_explains, misconception_trap, knowledge_check) never dim the learner

Usage: `python3 tools/viewer_experience_agent.py data/<production-dir>` (pre-render, writes fixes) or add `--video` + `--no-fix` for verification only.
