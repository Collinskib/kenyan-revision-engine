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
