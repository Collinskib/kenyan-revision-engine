# Competitive Intelligence and Continuous Learning

This project now includes a competitive-intelligence layer above the existing revision-video production system. Its purpose is not to copy other channels. It studies public educational YouTube evidence, converts observations into explicit improvement hypotheses, tests one production variable at a time, and only then promotes validated low-risk techniques into production guidance.

## Architecture

```text
public competitor/channel evidence
        │
        ▼
tools/competitive_intelligence.py
        │  observations + evidence
        ▼
tools/innovation_evaluator.py
        │  scored improvement cards
        ▼
tools/experiments.py
        │  controlled tests; no winners without evidence
        ▼
tools/learning_analyst.py
        │  validated/rejected learning
        ▼
data/youtube-intelligence/knowledge/production-guidance.json
        │
        ▼
tools/production_brief.py → future script/video production
        │
        ▼
YouTube analytics + scene-mapped retention
```

The existing script, video, QA, publishing and analytics agents remain responsible for production. The intelligence layer improves the instructions they receive; it does not replace them.

## State model

Improvements are deliberately separated into states:

| State | Meaning |
| --- | --- |
| `discovered` / `awaiting-experiment` | promising hypothesis, not a production rule |
| `testing` | assigned to one controlled experiment |
| `approved-immediate` | low-risk educational/script improvement that may guide individual videos while still being measured |
| `proven` | supported by adequate controlled evidence |
| `requires-human-approval` | strategic or higher-risk template change |
| `rejected` / `failed` | tested negatively or shown unsafe; do not re-test without new evidence |
| `superseded` | closed because a cleaner controlled design replaced it before evidence matured; not a rejection and not proof |
| `evidence-stale` | no longer supported after classifier/evidence corrections; retained for audit but excluded from production guidance |

Integration levels:

| Level | Use |
| --- | --- |
| Immediate | minor low-risk script/educational improvements; still measured |
| Experimental | tested on selected comparable videos before adoption |
| Strategic | major format/template changes; require human approval even if evidence is promising |

Only techniques marked `proven`, `risk_level=low` and `auto_apply=true` appear in `automatic_low_risk` production guidance.

## Files

```text
data/youtube-intelligence/
├── competitors/
│   ├── competitor-database.json
│   ├── channel-observations/
│   └── video-analysis/
├── discoveries/
│   ├── discovered-ideas.json
│   └── opportunity-reports/   # JSON + human-readable opportunity cards
├── experiments/
│   ├── experiment-backlog.json
│   ├── active-experiments.json
│   └── completed-experiments.json
├── knowledge/
│   ├── proven-techniques.md
│   ├── failed-techniques.md
│   ├── audience-insights.md
│   ├── production-best-practices.md
│   └── production-guidance.json
├── performance/
│   └── improvement-history.md
└── reports/
```

The canonical state is in `data/learning.sqlite`; these files are transparent mirrors for agents and human review.


Recommended channel categories are `kenyan-cbc-kjsea`, `kenyan-kcse`, `international-education`, `educational-entertainment` and `short-form-education`. Keep the active monitoring shortlist curated; broad search results may remain inactive candidates so they do not distort the evidence base.

## Commands

Search public YouTube metadata and store candidate channels/videos:

```bash
python3 tools/competitive_intelligence.py search "CBC Grade 8 revision Kenya" \
  --category kenyan-cbc --max-results 8
```

Promote a relevant channel to the monitored shortlist and analyze recent public videos:

```bash
python3 tools/competitive_intelligence.py analyze-channel UC... \
  --category kenyan-cbc --max-videos 12 \
  --notes "why this channel is relevant"
```

Analyze one public video:

```bash
python3 tools/competitive_intelligence.py analyze-video VIDEO_ID --category kenyan-cbc --transcripts
```

Generate improvement cards from observations:

```bash
python3 tools/innovation_evaluator.py evaluate
```

Create one controlled experiment from a non-strategic idea:

```bash
python3 tools/innovation_evaluator.py create-experiment idea-format-active-recall
```

Generate the mandatory pre-production brief:

```bash
python3 tools/production_brief.py --video-type longform --production-key <production>
python3 tools/production_brief.py --video-type short --production-key <short>
```

Review active experiments after enough comparable videos have analytics:

```bash
python3 tools/learning_analyst.py
```

Refresh every active monitored channel:

```bash
python3 tools/competitive_intelligence.py refresh --max-videos 8 --transcripts
```

Run the full recurring cycle — refresh monitored channels, re-evaluate ideas, review active experiments, regenerate reports and production briefs:

```bash
python3 tools/intelligence_cycle.py --max-videos 8
```

The cycle first refreshes own-channel analytics when possible, including retention curves for videos assigned to active experiments. Analytics failure is logged but does not fabricate metrics or block the rest of the cycle. The cycle does not auto-create or auto-adopt experiments by itself; it preserves the controlled-evidence workflow.

Generate reports:

```bash
python3 tools/competitive_intelligence.py report
python3 tools/learning_report.py
```

## What the analyzer can and cannot infer

The analyzer uses official YouTube Data API public metadata: title, description, chapters in descriptions, duration, tags, public view/like/comment counts, channel statistics and publication timing. With `--transcripts`, it also analyzes publicly exposed transcripts/captions for opening style, prediction-pause prompts, distractor explanation, visual cueing, pacing proxies and CTA placement. Transcript evidence shows what technique is present; it still does not prove that the technique caused the video's performance.

By default it downloads public thumbnails into `competitors/video-analysis/thumbnails/` and extracts cautious visual-salience features such as brightness, contrast, saturation, edge intensity and dominant colors. These are review features only. OCR, face detection, brand-layout interpretation and final thumbnail judgment require a vision-capable agent/human review; the system must not claim a thumbnail technique works merely because it looks similar to a competitor's.

The analyzer records evidence and confidence; it does not claim access to competitor CTR, retention or private analytics. Public-video outperformance is normalized using views per day against the sampled channel median, but it remains a weak correlation signal rather than proof of causation.

Comment analysis is implemented through the official comments API, but the current OAuth token does not have the required scope (`commentThreads` returned insufficient-permission errors during the first validation run). Until re-consent adds that scope, comment-driven audience insights must remain unavailable rather than fabricated.

## Production integration rule

Before every production, run both:

```bash
python3 tools/lessons.py preflight
python3 tools/production_brief.py --video-type longform --production-key <production>
```

The production brief separates:

1. automatic proven low-risk guidance;
2. the single active experiment allowed for that production;
3. ideas awaiting evidence;
4. strategic ideas requiring human approval;
5. failed/rejected techniques not to repeat;
6. measurement objectives and defect-memory requirements.

Apply at most one active experimental variable per comparable video. Do not stack multiple unproven changes, because stacked changes make retention/CTR evidence impossible to interpret.

## Guardrails

- Never copy a competitor's script, branding, thumbnail layout or distinctive presentation.
- Learn principles and create original adaptations for Excel with Tr Collo.
- Never infer competitor retention or CTR from public view counts alone.
- Public popularity is a lead, not proof.
- Correlation is not causation.
- Educational correctness, curriculum relevance and honest packaging outrank engagement.
- Do not optimize for raw views alone.
- Do not declare winners without adequate evidence.
- Failed experiments are valuable knowledge and must remain visible.
