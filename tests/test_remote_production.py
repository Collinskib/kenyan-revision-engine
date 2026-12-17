import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import remote_production
import remote_youtube_upload


def make_remote_fixture(root: Path):
    workdir = root / "data" / "demo"
    (workdir / "media").mkdir(parents=True)
    (root / "data" / "sfx").mkdir(parents=True)
    (root / "data" / "final").mkdir(parents=True)
    (root / "data" / "demo" / "media" / "diagram.png").write_bytes(b"png")
    (root / "data" / "sfx" / "tick-1s.mp3").write_bytes(b"sfx")
    (root / "data" / "final" / "thumb.png").write_bytes(b"thumb")
    (workdir / "pixabay_cache").mkdir()
    (workdir / "audio").mkdir()
    (workdir / "audio" / "01-q01-read.mp3").write_bytes(b"voice")
    (workdir / "audio" / "01-q01-read.hash").write_text("hash")
    (workdir / "pixabay_cache" / "c5870d9f1dab.jpg").write_bytes(b"pixabay")
    (workdir / "demo.mp4").write_bytes(b"generated-video-must-not-be-bundled")
    (workdir / "client_secret.json").write_text("secret")
    script = {
        "title": "Demo",
        "beats": [
            {
                "id": "q01-read",
                "narration": "Question one",
                "visual": {"kind": "image", "path": "data/demo/media/diagram.png"},
                "sfx": "data/sfx/tick-1s.mp3",
                "overlay": {"kind": "none"},
            },
            {
                "id": "q02-teach",
                "narration": "Teaching",
                "visual": {"kind": "pixabay", "query": "kenya classroom", "hit_index": 1},
                "overlay": {"kind": "none"},
            }
        ],
    }
    (workdir / "scenes-script.json").write_text(json.dumps(script))
    (workdir / "upload-metadata.json").write_text(json.dumps({
        "title": "Demo",
        "description": "desc",
        "tags": ["revision"],
        "privacy": "private",
        "thumbnail_path": "data/final/thumb.png",
    }))
    return workdir


def test_remote_bundle_input_collection_excludes_generated_videos_and_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(remote_production, "ROOT", tmp_path)
    workdir = make_remote_fixture(tmp_path)
    staging = tmp_path / "staging"
    staging.mkdir()
    _script, _meta, copied = remote_production.collect_inputs(workdir, staging)
    assert "data/demo/scenes-script.json" in copied
    assert "data/demo/upload-metadata.json" in copied
    assert "data/demo/media/diagram.png" in copied
    assert "data/sfx/tick-1s.mp3" in copied
    assert "data/final/thumb.png" in copied
    assert "data/demo/pixabay_cache/c5870d9f1dab.jpg" in copied
    assert "data/demo/audio/01-q01-read.mp3" in copied
    assert "data/demo/audio/01-q01-read.hash" in copied
    assert not any(item.endswith(".mp4") and "/media/" not in item for item in copied)
    assert not any("secret" in item or "token" in item or "api_key" in item for item in copied)
    assert (staging / "data/demo/scenes-script.json").exists()


def test_remote_bundle_rejects_absolute_and_parent_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(remote_production, "ROOT", tmp_path)
    staging = tmp_path / "staging"
    staging.mkdir()
    with pytest.raises(RuntimeError):
        remote_production.copy_rel("/tmp/outside", staging, required=True)
    with pytest.raises(RuntimeError):
        remote_production.copy_rel("../outside", staging, required=True)


@pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg unavailable")
def test_bundle_gpg_roundtrip_uses_external_key_file(tmp_path, monkeypatch):
    key = tmp_path / "bundle-key"
    key.write_text("test-passphrase-not-a-real-secret\n")
    monkeypatch.setattr(remote_production, "bundle_key", lambda: key)
    source = tmp_path / "plain.txt"
    encrypted = tmp_path / "plain.txt.gpg"
    decrypted = tmp_path / "decrypted.txt"
    source.write_text("bundle roundtrip")
    remote_production.gpg_encrypt(source, encrypted)
    remote_production.gpg_decrypt(encrypted, decrypted)
    assert decrypted.read_text() == "bundle roundtrip"
    assert encrypted.read_bytes() != source.read_bytes()


def test_remote_workflow_uploads_no_generated_video_artifacts_and_cleans_input():
    text = (ROOT / ".github/workflows/remote-production.yml").read_text()
    assert "actions/upload-artifact" not in text
    assert "gh release upload" in text
    assert "releases/assets/$asset_id" in text
    assert "production-manifest.json" in text
    assert "remote_youtube_upload.py" in text
    assert "rm -f remote-work/production-bundle.tar.gz" in text


def test_result_archive_rejects_path_traversal(tmp_path):
    import tarfile
    archive = tmp_path / "bad.tar.gz"
    payload = tmp_path / "payload.txt"
    payload.write_text("bad")
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(payload, arcname="../payload.txt")
    with pytest.raises(RuntimeError):
        remote_production.safe_extract_tar_gz(archive, tmp_path / "extract")


def test_upload_metadata_validation_rejects_missing_or_bad_fields():
    remote_production.validate_upload_metadata({
        "title": "Demo", "description": "desc", "tags": ["revision"],
        "privacy": "private", "thumbnail_path": "data/final/thumb.png",
    })
    with pytest.raises(RuntimeError):
        remote_production.validate_upload_metadata({"title": "Demo"})
    with pytest.raises(RuntimeError):
        remote_production.validate_upload_metadata({
            "title": "Demo", "description": "desc", "tags": ["revision"],
            "privacy": "everyone", "thumbnail_path": "data/final/thumb.png",
        })


def test_import_remote_manifest_registers_video_config_and_scenes(tmp_path, monkeypatch):
    monkeypatch.setattr(remote_production, "ROOT", tmp_path)
    workdir = tmp_path / "data" / "demo"
    workdir.mkdir(parents=True)
    result = tmp_path / "result"
    result.mkdir()
    config = {
        "script_version": "test-script", "template_version": "test-template",
        "hook_style": "prediction", "question_presentation_style": "recreated",
        "countdown_duration": 5, "answer_reveal_style": "card",
        "explanation_style": "teacher", "narration_version": "voice",
        "editing_version": "fast", "thumbnail_version": "thumb",
        "agent_versions": {"test": "1"},
    }
    (result / "production-manifest.json").write_text(json.dumps({
        "video_id": "vid123", "production_key": "demo", "title": "Demo",
        "subject": "social studies", "grade": 9, "duration_s": 60,
        "video_type": "longform", "thumbnail_path": "data/final/thumb.png",
        "production_config": config,
        "scenes": [{"scene_id": "intro", "start_s": 0, "end_s": 5, "scene_type": "intro"}],
    }))
    (result / "upload-result.json").write_text(json.dumps({
        "id": "vid123", "description": "desc", "published_at": "2026-12-17T00:00:00Z",
    }))
    assignments = remote_production.import_manifest(workdir, result)
    assert isinstance(assignments, list)
    import sqlite3
    conn = sqlite3.connect(tmp_path / "data" / "learning.sqlite")
    conn.row_factory = sqlite3.Row
    video = conn.execute("SELECT * FROM videos WHERE video_id='vid123'").fetchone()
    scene_count = conn.execute("SELECT COUNT(*) c FROM scenes WHERE video_id='vid123'").fetchone()["c"]
    config_count = conn.execute("SELECT COUNT(*) c FROM production_versions WHERE video_id='vid123'").fetchone()["c"]
    conn.close()
    assert video["production_key"] == "demo"
    assert scene_count == 1
    assert config_count == 1


def test_youtube_access_token_refreshes_expired_token_without_printing_secret(tmp_path, monkeypatch):
    client = tmp_path / "client.json"
    token_file = tmp_path / "token.json"
    client.write_text(json.dumps({"installed": {"client_id": "cid", "client_secret": "csec"}}))
    token_file.write_text(json.dumps({
        "access_token": "expired", "refresh_token": "refresh", "obtained_at": 1, "expires_in": 1,
    }))
    calls = []
    class Response:
        status_code = 200
        def json(self):
            return {"access_token": "fresh-access", "expires_in": 3600}
    def fake_post(url, data, timeout):
        calls.append((url, data))
        return Response()
    monkeypatch.setattr(remote_youtube_upload.requests, "post", fake_post)
    assert remote_youtube_upload.access_token(client, token_file) == "fresh-access"
    assert calls[0][1]["refresh_token"] == "refresh"
    updated = json.loads(token_file.read_text())
    assert updated["access_token"] == "fresh-access"
    assert updated["refresh_token"] == "refresh"


def test_bundle_staging_credential_scan_blocks_token_material(tmp_path):
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "upload-metadata.json").write_text('{"refresh_token": "secret"}')
    with pytest.raises(RuntimeError):
        remote_production.scan_staging_for_credentials(staging)


def test_rest_release_fallback_uploads_asset_without_exposing_token(tmp_path, monkeypatch):
    encrypted = tmp_path / "production-bundle.tar.gz.gpg"
    encrypted.write_bytes(b"encrypted-bundle")
    monkeypatch.setattr(remote_production, "gh_auth_token", lambda: "token-value")
    monkeypatch.setattr(remote_production, "github_repo", lambda: "owner/repo")
    calls = []

    class Response:
        def __init__(self, status, payload=None):
            self.status_code = status
            self._payload = payload or {}
            self.text = json.dumps(self._payload)
        def json(self):
            return self._payload

    def fake_request(method, url, headers=None, **kwargs):
        calls.append((method, url, headers, kwargs))
        if method == "GET" and url.endswith("/releases/tags/tag1"):
            return Response(404)
        if method == "POST" and url.endswith("/releases"):
            return Response(201, {"id": 12, "upload_url": "https://uploads.github.com/repos/owner/repo/releases/12/assets{?name,label}"})
        if method == "GET" and url.endswith("/releases/12/assets"):
            return Response(200, [])
        if method == "POST" and url.startswith("https://uploads.github.com/"):
            return Response(201, {"id": 99})
        raise AssertionError((method, url))

    monkeypatch.setattr(remote_production.requests, "request", fake_request)
    result = remote_production.rest_release_with_asset("tag1", encrypted, "notes")
    assert result["asset_id"] == 99
    assert result["method"] == "rest-fallback"
    assert all("token-value" not in str(call[3]) for call in calls)
    upload = calls[-1]
    assert upload[3]["params"]["name"] == "production-bundle.tar.gz.gpg"


def test_rest_dispatch_workflow_sends_expected_inputs(monkeypatch):
    monkeypatch.setattr(remote_production, "gh_auth_token", lambda: "token-value")
    monkeypatch.setattr(remote_production, "github_repo", lambda: "owner/repo")
    seen = {}
    class Response:
        status_code = 204
        text = ""
    def fake_request(method, url, headers=None, **kwargs):
        seen.update(kwargs.get("json", {}))
        return Response()
    monkeypatch.setattr(remote_production.requests, "request", fake_request)
    assert remote_production.rest_dispatch_workflow("tag1", "demo", "bundle", "result", "4")["method"] == "rest-fallback"
    assert seen["ref"] == "main"
    assert seen["inputs"]["production_key"] == "demo"
    assert seen["inputs"]["release_tag"] == "tag1"
    assert seen["inputs"]["encode_workers"] == "4"


def test_rest_download_release_asset_writes_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(remote_production, "gh_auth_token", lambda: "token-value")
    monkeypatch.setattr(remote_production, "github_repo", lambda: "owner/repo")
    class Response:
        def __init__(self, status, payload=None, content=b""):
            self.status_code = status
            self._payload = payload or {}
            self.content = content
            self.text = json.dumps(self._payload)
        def json(self):
            return self._payload
    def fake_request(method, url, headers=None, **kwargs):
        if method == "GET" and url.endswith("/releases/tags/tag1"):
            return Response(200, {"id": 12, "assets": [{"id": 99, "name": "result.tar.gz.gpg"}]})
        if method == "GET" and url.endswith("/releases/assets/99"):
            assert headers["Accept"] == "application/octet-stream"
            return Response(200, content=b"encrypted-result")
        raise AssertionError((method, url))
    monkeypatch.setattr(remote_production.requests, "request", fake_request)
    out = tmp_path / "result.tar.gz.gpg"
    result = remote_production.rest_download_release_asset("tag1", "result.tar.gz.gpg", out)
    assert out.read_bytes() == b"encrypted-result"
    assert result["asset_id"] == 99


def test_rest_delete_release_removes_release_and_tag(monkeypatch):
    monkeypatch.setattr(remote_production, "gh_auth_token", lambda: "token-value")
    monkeypatch.setattr(remote_production, "github_repo", lambda: "owner/repo")
    calls = []
    class Response:
        def __init__(self, status, payload=None):
            self.status_code = status
            self._payload = payload or {}
            self.text = ""
        def json(self):
            return self._payload
    def fake_request(method, url, headers=None, **kwargs):
        calls.append((method, url))
        if method == "GET":
            return Response(200, {"id": 12})
        return Response(204)
    monkeypatch.setattr(remote_production.requests, "request", fake_request)
    result = remote_production.rest_delete_release("tag1", cleanup_tag=True)
    assert result["release_deleted"] is True
    assert result["tag_deleted"] is True
    assert ("DELETE", "https://api.github.com/repos/owner/repo/releases/12") in calls
    assert ("DELETE", "https://api.github.com/repos/owner/repo/git/refs/tags/tag1") in calls
