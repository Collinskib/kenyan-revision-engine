# Remote GitHub Actions production

Use this workflow when a long-form production would consume too much local rendering time. The repository is public, so production inputs are transferred only as encrypted temporary release assets. Rendered videos and thumbnails must never be stored as GitHub artifacts or committed to the repository.

## Stored secrets

These values are stored only as private GitHub repository secrets:

- `PIXABAY_API_KEY`
- `YOUTUBE_CLIENT_SECRET_JSON`
- `YOUTUBE_TOKEN_JSON`
- `PRODUCTION_BUNDLE_KEY`

Never print, commit, or copy them into the repository. The local bundle key is `~/.config/revision-youtube-ai/bundle-key`; protect it like a credential.

## What the workflow does

`.github/workflows/remote-production.yml` performs this sequence:

1. Downloads the AES256-GPG-encrypted input bundle from a temporary GitHub release.
2. Decrypts and safely unpacks it inside the ephemeral runner.
3. Installs Python dependencies, ffmpeg, DejaVu fonts, and GPG.
4. Injects Pixabay and YouTube credentials from GitHub secrets.
5. Renders with `tools/parallel_scene_build.py`.
6. Runs `tools/qa_gate.py` and an ffmpeg decode check.
7. Uploads the rendered video directly to YouTube as private.
8. Sets the thumbnail.
9. Deletes the encrypted input bundle asset immediately after successful YouTube upload.
10. Builds the production manifest and postmortem.
11. Recomputes YouTube chapters from encoded scene timestamps, enforces YouTube spacing rules, updates local metadata, and patches the uploaded video description without changing privacy/status fields.
12. Uploads only a small encrypted metadata/result bundle.
13. Rejects the result bundle if it contains generated media such as MP4, PNG, JPG, or WebP files.

The workflow must never use `actions/upload-artifact` for rendered videos, thumbnails, frames, or production media.

## Export and trigger a remote production

Prepare the production locally first. Required inputs include:

- `data/<production>/scenes-script.json`
- recreated/reviewed local media under `data/<production>/media/`
- reviewed Pixabay cache assets where applicable
- hash-validated TTS audio cache where available
- SFX under `data/sfx/`
- generated thumbnail
- chapters/description files where available
- `data/<production>/upload-metadata.json` with title, description, tags, category, privacy, and thumbnail path

Then run:

```bash
python3 tools/remote_production.py export data/<production>
```

Example:

```bash
python3 tools/remote_production.py export data/g9social
```

The exporter writes `data/<production>/remote-run.json` containing the release tag, input asset name, result asset name, and trigger status. If the GitHub CLI upload or workflow dispatch fails because of a short TLS/API timeout on a slow connection, the exporter automatically retries the same operation through authenticated GitHub REST calls with longer timeouts; the record shows whether `gh` or `rest-fallback` was used.

Useful options:

```bash
# Upload the encrypted bundle but do not dispatch the workflow
python3 tools/remote_production.py export data/<production> --no-trigger

# Validate packaging/encryption locally without creating a public release
python3 tools/remote_production.py export data/<production> --package-only
```

## Monitor the workflow

```bash
gh run list --workflow=remote-production.yml -R Collinskib/kenyan-revision-engine
gh run watch <run-id> -R Collinskib/kenyan-revision-engine
```

Or open the Actions tab in GitHub and select `remote-production`.

## Collect results and clean the temporary release

After the workflow succeeds, collect the small encrypted result bundle and import the production manifest into `data/learning.sqlite`:

```bash
python3 tools/remote_production.py collect data/<production> \
  --tag <release-tag> \
  --delete-release
```

Use the `<release-tag>` recorded in `data/<production>/remote-run.json`.

This copies metadata files such as `upload-result.json`, `production-manifest.json`, `postmortem.json`, QA output, captions, and logs back into the local production directory, imports the timestamped scene map into the learning database, and deletes the temporary release/tag. Collection and cleanup also fall back to longer-timeout authenticated REST calls if the GitHub CLI hits local TLS/API timeouts.

## Failure handling

If the workflow fails before upload, the encrypted input bundle may remain in the temporary release for debugging or retry. It is encrypted, but delete the release when it is no longer needed:

```bash
gh release delete <release-tag> --cleanup-tag --yes -R Collinskib/kenyan-revision-engine
```

Do not rerun a production blindly. Inspect the workflow log first, fix the underlying renderer/asset/credential problem, then export a fresh bundle.

## Repository hygiene rules

- Do not commit rendered MP4s, generated thumbnails, frames, production media, source papers, production databases, or TTS/audio caches.
- Generated production data belongs under ignored `data/` paths.
- The only intentional small data exceptions currently tracked are:
  - `data/answers/grade7-agriculture-end-t2-2026.json`
  - `data/lessons.jsonl`
  - `data/papers-registry.json`
- Remote result bundles must remain metadata-only.
- Videos remain private until human review approves accuracy, rights, narration, and packaging.

## Current validation baseline

When this workflow was installed, the following passed:

- 68 unit/integration tests
- pipeline validation
- compile checks
- fast parallel scene assembly smoke test
- encrypted bundle roundtrip
- GitHub release upload/download/delete roundtrip
- workflow syntax validation
- secret scan with zero hits
- GitHub CI run on the public repository
- automated post-upload chapter correction workflow syntax validation
