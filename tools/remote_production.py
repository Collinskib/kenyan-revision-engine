"""Export encrypted production bundles for GitHub Actions remote rendering.

The bundle contains only production inputs (script, local diagrams, metadata, SFX and
thumbnail). It is symmetrically encrypted before being uploaded as a temporary release
asset because the repository is public. Rendered videos are never uploaded back to
GitHub; the workflow uploads them directly to YouTube and then deletes the input
bundle asset. Result bundles contain only small JSON/text production records.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

import requests
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY_FILE = Path.home() / ".config" / "revision-youtube-ai" / "bundle-key"
WORKFLOW = "remote-production.yml"


def run(cmd, **kwargs):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, **kwargs)


def bundle_key(create=True):
    if KEY_FILE.exists():
        return KEY_FILE
    if not create:
        raise RuntimeError(f"bundle key not found: {KEY_FILE}")
    import secrets
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(secrets.token_urlsafe(48))
    KEY_FILE.chmod(0o600)
    return KEY_FILE


def copy_rel(rel, staging: Path, required=False):
    if not rel:
        return False
    rel = str(rel)
    path = Path(rel)
    if path.is_absolute() or ".." in path.parts:
        raise RuntimeError(f"unsafe bundle path: {rel}")
    src = ROOT / path
    if not src.exists():
        if required:
            raise RuntimeError(f"required bundle input missing: {rel}")
        return False
    dst = staging / path
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def validate_upload_metadata(meta):
    missing = [key for key in ["title", "description", "tags", "privacy", "thumbnail_path"] if not meta.get(key)]
    if missing:
        raise RuntimeError(f"upload-metadata.json missing required field(s): {', '.join(missing)}")
    if meta["privacy"] not in {"private", "unlisted", "public"}:
        raise RuntimeError(f"invalid privacy value: {meta['privacy']}")
    if not isinstance(meta["tags"], list):
        raise RuntimeError("upload-metadata tags must be a list")


def collect_inputs(workdir: Path, staging: Path):
    script_path = workdir / "scenes-script.json"
    meta_path = workdir / "upload-metadata.json"
    if not script_path.exists():
        raise RuntimeError(f"missing {script_path}")
    if not meta_path.exists():
        raise RuntimeError(f"missing {meta_path}; create title/description/tags metadata first")
    script = json.loads(script_path.read_text())
    copied = set()

    def add(rel, required=False):
        if copy_rel(rel, staging, required):
            copied.add(str(rel))

    add(script_path.relative_to(ROOT), required=True)
    add(meta_path.relative_to(ROOT), required=True)
    for optional in ["upload-description.txt", "chapters.txt", "pixabay-review-notes.json"]:
        add((workdir / optional).relative_to(ROOT))

    media = workdir / "media"
    if media.exists():
        for item in media.rglob("*"):
            if item.is_file():
                add(item.relative_to(ROOT))

    # Narration audio is small compared with video clips. Carrying the hash-validated
    # TTS cache forward avoids re-synthesizing the same approved voiceover inside the
    # runner; rendered clips/frames are deliberately never bundled.
    audio = workdir / "audio"
    if audio.exists():
        for item in audio.rglob("*"):
            if item.is_file() and item.suffix in {".mp3", ".hash"}:
                add(item.relative_to(ROOT))

    for beat in script.get("beats", []):
        visual = beat.get("visual") or {}
        overlay = beat.get("overlay") or {}
        if visual.get("kind") == "image":
            add(visual.get("path"), required=True)
        elif visual.get("kind") in {"pixabay", "pixabay_video"}:
            query = visual.get("query", "")
            hit_index = visual.get("hit_index", 0)
            prefix = "video:" if visual.get("kind") == "pixabay_video" else ""
            digest = hashlib.sha1(f"{prefix}{query}|hit{hit_index}".encode()).hexdigest()[:12]
            suffixes = [".mp4", ".jpg"] if visual.get("kind") == "pixabay_video" else [".jpg"]
            for suffix in suffixes:
                cached = workdir / "pixabay_cache" / f"{digest}{suffix}"
                if cached.exists():
                    add(cached.relative_to(ROOT))
        image = overlay.get("image")
        if image:
            add(image, required=True)
        for key in ["sfx", "mix_sfx"]:
            if beat.get(key):
                add(beat[key], required=True)
        if overlay.get("mix_sfx"):
            add(overlay["mix_sfx"], required=True)

    meta = json.loads(meta_path.read_text())
    validate_upload_metadata(meta)
    if meta.get("thumbnail_path"):
        add(meta["thumbnail_path"], required=True)
    return script, meta, sorted(copied)


def scan_staging_for_credentials(staging: Path):
    denied = [b"ya29.", b"\"refresh_token\"", b"\"client_secret\"", b"oauth2.googleapis.com/token"]
    for item in staging.rglob("*"):
        if not item.is_file() or item.stat().st_size > 2_000_000:
            continue
        data = item.read_bytes()
        for marker in denied:
            if marker in data:
                raise RuntimeError(f"possible credential material in bundle input: {item.relative_to(staging)}")


def make_tar_gz(staging: Path, output: Path):
    with tarfile.open(output, "w:gz", compresslevel=6) as tar:
        for item in sorted(staging.rglob("*")):
            if item.is_file():
                tar.add(item, arcname=item.relative_to(staging))


def safe_extract_tar_gz(archive: Path, destination: Path):
    destination = destination.resolve()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            name = Path(member.name)
            if name.is_absolute() or ".." in name.parts or member.issym() or member.islnk():
                raise RuntimeError(f"unsafe result archive member: {member.name}")
            target = (destination / name).resolve()
            if destination not in target.parents and target != destination:
                raise RuntimeError(f"result archive member escapes destination: {member.name}")
        tar.extractall(destination)


def gpg_encrypt(input_path: Path, output_path: Path):
    run([
        "gpg", "--batch", "--yes", "--cipher-algo", "AES256", "--compress-algo", "none",
        "--passphrase-file", str(bundle_key()), "--output", str(output_path),
        "--symmetric", str(input_path),
    ])


def gpg_decrypt(input_path: Path, output_path: Path):
    run([
        "gpg", "--batch", "--yes", "--passphrase-file", str(bundle_key()),
        "--output", str(output_path), "--decrypt", str(input_path),
    ])



def gh_auth_token():
    proc = subprocess.run(["gh", "auth", "token"], text=True, capture_output=True)
    if proc.returncode or not proc.stdout.strip():
        raise RuntimeError("could not read GitHub CLI token for REST fallback")
    return proc.stdout.strip()


def github_repo():
    proc = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], text=True, capture_output=True)
    if proc.returncode or "/" not in proc.stdout:
        raise RuntimeError("could not determine GitHub repository for REST fallback")
    return proc.stdout.strip()


def github_rest(method, url, token, retries=4, **kwargs):
    headers = kwargs.pop("headers", {})
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        **headers,
    }
    kwargs.setdefault("timeout", 120)
    last_exc = None
    response = None
    for attempt in range(retries):
        try:
            response = requests.request(method, url, headers=headers, **kwargs)
            if response.status_code < 500:
                return response
        except requests.RequestException as exc:
            last_exc = exc
        time.sleep(min(5 * (attempt + 1), 20))
    if response is not None:
        return response
    raise RuntimeError(f"GitHub REST request failed after retries: {last_exc}")


def rest_release_with_asset(tag, encrypted: Path, notes: str):
    """Create/update a release and upload one asset using authenticated REST.

    This fallback exists because gh's fixed short API timeout can fail on slow or
    unstable residential connections even when ordinary HTTPS requests succeed.
    It never prints the token or asset contents.
    """
    token = gh_auth_token()
    repo = github_repo()
    api = f"https://api.github.com/repos/{repo}"
    response = github_rest("GET", f"{api}/releases/tags/{tag}", token)
    if response.status_code == 200:
        release = response.json()
    elif response.status_code == 404:
        response = github_rest("POST", f"{api}/releases", token, json={
            "tag_name": tag,
            "target_commitish": "main",
            "name": tag,
            "body": notes,
            "draft": False,
            "prerelease": False,
        })
        if response.status_code not in (200, 201):
            raise RuntimeError(f"REST release create failed: {response.status_code} {response.text[:500]}")
        release = response.json()
    else:
        raise RuntimeError(f"REST release lookup failed: {response.status_code} {response.text[:500]}")

    asset_name = encrypted.name
    release_id = release["id"]
    response = github_rest("GET", f"{api}/releases/{release_id}/assets", token)
    if response.status_code == 200:
        for asset in response.json():
            if asset.get("name") == asset_name:
                delete = github_rest("DELETE", f"{api}/releases/assets/{asset['id']}", token)
                if delete.status_code not in (200, 204):
                    raise RuntimeError(f"REST existing asset delete failed: {delete.status_code} {delete.text[:300]}")
    upload_url = release["upload_url"].split("{")[0]
    with encrypted.open("rb") as fh:
        response = github_rest("POST", upload_url, token,
                               params={"name": asset_name, "label": asset_name},
                               headers={"Content-Type": "application/octet-stream"}, data=fh)
    if response.status_code not in (200, 201):
        raise RuntimeError(f"REST asset upload failed: {response.status_code} {response.text[:500]}")
    return {"release_id": release_id, "asset_id": response.json().get("id"), "method": "rest-fallback"}


def rest_dispatch_workflow(tag, production_key, asset_name, result_asset, encode_workers):
    token = gh_auth_token()
    repo = github_repo()
    api = f"https://api.github.com/repos/{repo}"
    response = github_rest("POST", f"{api}/actions/workflows/{WORKFLOW}/dispatches", token, json={
        "ref": "main",
        "inputs": {
            "production_key": production_key,
            "release_tag": tag,
            "bundle_asset": asset_name,
            "result_asset": result_asset,
            "encode_workers": str(encode_workers),
        },
    })
    if response.status_code not in (200, 201, 204):
        raise RuntimeError(f"REST workflow dispatch failed: {response.status_code} {response.text[:500]}")
    return {"method": "rest-fallback"}

def release_exists(tag):
    return subprocess.run(["gh", "release", "view", tag], text=True, capture_output=True).returncode == 0


def export_bundle(args):
    workdir = (ROOT / args.workdir).resolve() if not Path(args.workdir).is_absolute() else Path(args.workdir)
    if not workdir.exists():
        raise RuntimeError(f"production workdir missing: {workdir}")
    production_key = workdir.name
    tag = args.tag or f"remote-{production_key}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    asset_name = args.asset_name
    result_asset = f"result-{production_key}.tar.gz.gpg"
    with tempfile.TemporaryDirectory(prefix="remote-bundle-") as td:
        tmp = Path(td)
        staging = tmp / "staging"
        staging.mkdir()
        script, meta, copied = collect_inputs(workdir, staging)
        manifest = {
            "production_key": production_key,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "title": meta.get("title"),
            "files": copied,
            "notes": "encrypted temporary input bundle for remote production; no source papers or rendered videos included",
        }
        (staging / "remote-bundle-manifest.json").write_text(json.dumps(manifest, indent=2))
        plain = tmp / "bundle.tar.gz"
        encrypted = tmp / asset_name
        scan_staging_for_credentials(staging)
        make_tar_gz(staging, plain)
        gpg_encrypt(plain, encrypted)

        if args.package_only:
            dest = workdir / "remote-bundle-test.tar.gz.gpg"
            shutil.copy2(encrypted, dest)
            print(str(dest))
            return

        upload_method = "gh"
        upload_error = None
        notes = "Encrypted temporary production bundle. Deleted automatically after successful remote upload."
        try:
            if not release_exists(tag):
                run(["gh", "release", "create", tag, str(encrypted), "--title", tag,
                     "--notes", notes])
            else:
                run(["gh", "release", "upload", tag, str(encrypted), "--clobber"])
        except subprocess.CalledProcessError as exc:
            upload_method = "rest-fallback"
            upload_error = ((exc.stderr or exc.stdout or str(exc)).strip()[:500])
            print(f"gh release upload failed; retrying with longer-timeout REST fallback: {upload_error}", flush=True)
            rest_release_with_asset(tag, encrypted, notes)

        trigger_error = None
        trigger_method = "gh"
        if not args.no_trigger:
            cmd = [
                "gh", "workflow", "run", WORKFLOW,
                "-f", f"production_key={production_key}",
                "-f", f"release_tag={tag}",
                "-f", f"bundle_asset={asset_name}",
                "-f", f"result_asset={result_asset}",
                "-f", f"encode_workers={args.encode_workers}",
            ]
            proc = subprocess.run(cmd, text=True, capture_output=True)
            if proc.returncode != 0:
                trigger_error = (proc.stderr or proc.stdout).strip()[:1000]
                print(f"gh workflow trigger failed; retrying with REST fallback: {trigger_error}", flush=True)
                try:
                    rest_dispatch_workflow(tag, production_key, asset_name, result_asset, args.encode_workers)
                    trigger_method = "rest-fallback"
                    trigger_error = None
                except Exception as exc:
                    trigger_error = str(exc)[:1000]
        record = {
            "production_key": production_key,
            "release_tag": tag,
            "bundle_asset": asset_name,
            "result_asset": result_asset,
            "created_at": manifest["created_at"],
            "files": copied,
            "triggered": not args.no_trigger and trigger_error is None,
            "trigger_error": trigger_error,
            "upload_method": upload_method,
            "upload_error_before_fallback": upload_error,
            "trigger_method": trigger_method,
        }
        (workdir / "remote-run.json").write_text(json.dumps(record, indent=2))
        print(json.dumps(record, indent=2))
        if trigger_error:
            raise RuntimeError(f"bundle uploaded but workflow trigger failed: {trigger_error}")



def rest_download_release_asset(tag, asset_name, destination: Path):
    """Download a release asset through authenticated REST when gh is too fragile."""
    token = gh_auth_token()
    repo = github_repo()
    api = f"https://api.github.com/repos/{repo}"
    response = github_rest("GET", f"{api}/releases/tags/{tag}", token)
    if response.status_code != 200:
        raise RuntimeError(f"REST release lookup failed: {response.status_code} {response.text[:500]}")
    release = response.json()
    asset = next((a for a in release.get("assets", []) if a.get("name") == asset_name), None)
    if not asset:
        raise RuntimeError(f"release {tag} does not contain asset {asset_name}")
    response = github_rest("GET", f"{api}/releases/assets/{asset['id']}", token,
                           headers={"Accept": "application/octet-stream"})
    if response.status_code != 200:
        raise RuntimeError(f"REST asset download failed: {response.status_code} {response.text[:500]}")
    destination.write_bytes(response.content)
    return {"release_id": release["id"], "asset_id": asset["id"], "method": "rest-fallback"}


def rest_delete_release(tag, cleanup_tag=True):
    token = gh_auth_token()
    repo = github_repo()
    api = f"https://api.github.com/repos/{repo}"
    response = github_rest("GET", f"{api}/releases/tags/{tag}", token)
    if response.status_code == 404:
        return {"release_deleted": True, "already_absent": True, "method": "rest-fallback"}
    if response.status_code != 200:
        raise RuntimeError(f"REST release lookup failed: {response.status_code} {response.text[:500]}")
    release_id = response.json()["id"]
    response = github_rest("DELETE", f"{api}/releases/{release_id}", token)
    if response.status_code not in (200, 204):
        raise RuntimeError(f"REST release delete failed: {response.status_code} {response.text[:500]}")
    tag_deleted = None
    if cleanup_tag:
        tag_response = github_rest("DELETE", f"{api}/git/refs/tags/{tag}", token)
        tag_deleted = tag_response.status_code in (200, 204, 404)
    return {"release_deleted": True, "tag_deleted": tag_deleted, "method": "rest-fallback"}

def import_manifest(workdir: Path, result_dir: Path):
    sys.path.insert(0, str(ROOT / "tools"))
    import learning_db
    import experiments
    manifest_file = result_dir / "production-manifest.json"
    if not manifest_file.exists():
        return []
    manifest = json.loads(manifest_file.read_text())
    upload = json.loads((result_dir / "upload-result.json").read_text()) if (result_dir / "upload-result.json").exists() else {}
    video_id = manifest.get("video_id") or upload.get("id")
    if not video_id:
        raise RuntimeError("remote result did not include a YouTube video id")
    conn = learning_db.connect(ROOT / "data" / "learning.sqlite")
    learning_db.upsert_video(conn, {
        "video_id": video_id,
        "production_key": manifest.get("production_key", workdir.name),
        "title": manifest.get("title"),
        "description": upload.get("description"),
        "subject": manifest.get("subject"),
        "grade": manifest.get("grade"),
        "topic": "end term 2 revision",
        "duration_s": manifest.get("duration_s"),
        "published_at": upload.get("published_at") or upload.get("uploaded_at"),
        "video_type": manifest.get("video_type"),
        "thumbnail_path": manifest.get("thumbnail_path"),
    })
    cfg = manifest.get("production_config", {})
    learning_db.upsert_production_version(conn, {
        "video_id": video_id,
        "production_key": manifest.get("production_key", workdir.name),
        **{k: cfg.get(k) for k in ["script_version", "template_version", "hook_style", "question_presentation_style", "countdown_duration", "answer_reveal_style", "explanation_style", "narration_version", "editing_version", "thumbnail_version"]},
        "agent_versions_json": json.dumps(cfg.get("agent_versions", {}), sort_keys=True),
        "config_json": json.dumps(cfg, sort_keys=True),
    })
    learning_db.replace_scenes(conn, video_id, manifest.get("scenes", []))
    assignments = experiments.auto_assign_video(conn, video_id, cfg)
    conn.commit(); conn.close()
    return assignments


def collect_bundle(args):
    workdir = (ROOT / args.workdir).resolve() if not Path(args.workdir).is_absolute() else Path(args.workdir)
    production_key = workdir.name
    tag = args.tag
    result_asset = args.result_asset or f"result-{production_key}.tar.gz.gpg"
    with tempfile.TemporaryDirectory(prefix="remote-result-") as td:
        tmp = Path(td)
        encrypted = tmp / result_asset
        download_method = "gh"
        download_error = None
        try:
            run(["gh", "release", "download", tag, "--pattern", result_asset, "--dir", str(tmp), "--clobber"])
        except subprocess.CalledProcessError as exc:
            download_method = "rest-fallback"
            download_error = ((exc.stderr or exc.stdout or str(exc)).strip()[:500])
            print(f"gh release download failed; retrying with REST fallback: {download_error}", flush=True)
            rest_download_release_asset(tag, result_asset, encrypted)
        plain = tmp / "result.tar.gz"
        extract = tmp / "extract"
        extract.mkdir()
        gpg_decrypt(encrypted, plain)
        safe_extract_tar_gz(plain, extract)
        copied = []
        for item in extract.rglob("*"):
            if not item.is_file():
                continue
            dst = workdir / item.relative_to(extract)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dst)
            copied.append(dst.name)
        assignments = import_manifest(workdir, extract)
        record = {
            "production_key": production_key,
            "release_tag": tag,
            "result_asset": result_asset,
            "copied_files": sorted(copied),
            "experiment_assignments": assignments,
        }
        record["download_method"] = download_method
        record["download_error_before_fallback"] = download_error
        if args.delete_release:
            proc = subprocess.run(["gh", "release", "delete", tag, "--cleanup-tag", "--yes"], text=True, capture_output=True)
            record["release_deleted"] = proc.returncode == 0
            record["release_delete_error"] = (proc.stderr or proc.stdout).strip()[:500] if proc.returncode else ""
            record["release_delete_method"] = "gh"
            if proc.returncode:
                print(f"gh release delete failed; retrying with REST fallback: {record['release_delete_error']}", flush=True)
                try:
                    delete_result = rest_delete_release(tag, cleanup_tag=True)
                    record["release_deleted"] = True
                    record["release_delete_method"] = "rest-fallback"
                    record["release_delete_error"] = ""
                    record["release_delete_fallback"] = delete_result
                except Exception as exc:
                    record["release_delete_error"] = str(exc)[:500]
        (workdir / "remote-collect.json").write_text(json.dumps(record, indent=2))
        print(json.dumps(record, indent=2))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    exp = sub.add_parser("export")
    exp.add_argument("workdir")
    exp.add_argument("--tag")
    exp.add_argument("--asset-name", default="production-bundle.tar.gz.gpg")
    exp.add_argument("--encode-workers", default="4")
    exp.add_argument("--no-trigger", action="store_true")
    exp.add_argument("--package-only", action="store_true", help="validate packaging/encryption without creating a public release")
    col = sub.add_parser("collect")
    col.add_argument("workdir")
    col.add_argument("--tag", required=True)
    col.add_argument("--result-asset")
    col.add_argument("--delete-release", action="store_true")
    args = ap.parse_args()
    if args.cmd == "export":
        export_bundle(args)
    else:
        collect_bundle(args)


if __name__ == "__main__":
    main()
