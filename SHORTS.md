# YouTube Shorts production pipeline

`src/revision_engine/shorts.py` implements a dedicated vertical Shorts pipeline. It is separate from the long-form scene renderer but shares the verified answer bank, TTS cache, generated SFX, brand system, YouTube uploader and `data/learning.sqlite` performance database.

## Approved formats

The script builder supports five formats:

1. `exam_challenge` — single-question examination challenge
2. `visual_id` — visual identification challenge
3. `concept_revision` — one-minute concept revision
4. `exam_mistake` — examination trap/mistake analysis
5. `rapid_fire` — three-question rapid-fire challenge

`exam_mistake` must not claim an empirically common learner misconception unless that claim is educator-verified. The research miner marks wrong options as candidates only.

## Production commands

Produce one Short:

```bash
.venv/bin/python tools/produce_short.py \
  --answers data/answers/grade7-agriculture-end-t2-2026.json \
  --format exam_challenge
```

Produce a specific source question, mainly for repair/reproduction:

```bash
.venv/bin/python tools/produce_short.py --format exam_challenge --question-id q001 --force
```

Produce a batch across formats. The selector avoids reusing a question across formats in the same calendar:

```bash
.venv/bin/python tools/batch_shorts.py --qa
```

Mine verified local answer banks for topic and misconception candidates:

```bash
python3 tools/shorts_research.py data/answers/grade7-agriculture-end-t2-2026.json
```

Run the independent quality gate:

```bash
.venv/bin/python tools/shorts_qa.py data/shorts/<content-id>/production-manifest.json
```

The gate checks educational consistency with the verified source, vertical technical format, duration, audio stream, captions, first-frame appeal, countdown structure and black-frame indicators. It writes `qa-report.json` and exits nonzero on failure.

## Publishing gate

Never upload a Short without human review. The wrapper refuses unless `--human-approved` is present and QA has passed:

```bash
.venv/bin/python tools/upload_short.py \
  data/shorts/<content-id>/production-manifest.json \
  --human-approved --privacy private
```

Scheduled publishing is supported with a future RFC3339 timestamp:

```bash
.venv/bin/python tools/upload_short.py data/shorts/<content-id>/production-manifest.json \
  --human-approved --privacy private --publish-at 2026-12-20T15:00:00Z
```

Uploads remain private unless the operator explicitly chooses another privacy state after approval.

## Analytics and self-improvement

Shorts are registered in `shorts_content` and linked to source questions/long-form papers in `shorts_relationships` inside `data/learning.sqlite`.

Collect available Shorts metrics:

```bash
python3 tools/shorts_analytics.py
```

Generate the Shorts dashboard:

```bash
python3 tools/shorts_dashboard.py
```

Metric availability:

| Metric | Official query API? | Notes |
| --- | --- | --- |
| views | yes | Analytics API |
| engagedViews | yes | Analytics API core metric |
| averageViewDuration | yes | Analytics API |
| averageViewPercentage | yes | Analytics API |
| likes/comments/shares/subscribers | yes | Analytics API |
| audience retention curve | yes | per-video retention report |
| shown in feed | no | YouTube Studio surface/export |
| viewed vs swiped away | no | YouTube Studio surface/export |

For Studio-only metrics, export CSV from YouTube Studio and import it:

```bash
python3 tools/import_studio_export.py <studio-export.csv> --start <YYYY-MM-DD> --end <YYYY-MM-DD>
```

Use `tools/experiments.py` for controlled comparisons of hook styles, countdown length, answer reveal style, explanation length, visual technique, narration pacing and endings. Do not declare a winner from one upload or a handful of views.

## Asset layout

Each production directory under `data/shorts/<content-id>/` contains:

- `script.json`
- `audio/` voiceover clips and master track
- `frames/` vertical layout frames
- `segments/` encoded video beats
- `captions/captions.srt`
- `production-manifest.json`
- final MP4
- `qa-report.json` after QA
- `upload-result.json` after upload

`data/shorts/content-calendar.json` prevents repeated source questions across formats and records production status.

## Current template

- 1080x1920, 9:16
- 30 fps H.264 MP4
- 48 kHz AAC mono
- sentence/chunk captions burned with a large bottom safe margin
- Excel with Tr Collo brand header/footer
- generated educational diagram for soil/pollution questions
- neutral exam-clue visual fallback for other topics

The visual fallback is deliberately neutral rather than inventing misleading topic imagery. Richer Pixabay visual selection should be added only with source records and human/contact-sheet review, consistent with the long-form asset rules.
