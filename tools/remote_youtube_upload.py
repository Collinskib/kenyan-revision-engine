"""Self-contained YouTube upload helper for GitHub Actions remote production.

Secrets are supplied as files created by the workflow; no credential is embedded in
this repository. The script uploads privately by default, sets an optional thumbnail,
verifies what YouTube reports, and writes upload-result.json into the production dir.
"""
import argparse
import json
import mimetypes
import time
from pathlib import Path

import requests

TOKEN_URI = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
API_VIDEOS = "https://www.googleapis.com/youtube/v3/videos"
THUMBNAIL_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CHUNK_SIZE = 16 * 1024 * 1024


def load_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))


def access_token(client_secret_path, token_path):
    client = load_json(client_secret_path)["installed"]
    token = load_json(token_path)
    now = int(time.time())
    expires_at = int(token.get("obtained_at", 0)) + int(token.get("expires_in", 0))
    if token.get("access_token") and expires_at - 120 > now:
        return token["access_token"]
    response = requests.post(TOKEN_URI, data={
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "refresh_token": token["refresh_token"],
        "grant_type": "refresh_token",
    }, timeout=60)
    if response.status_code != 200:
        raise RuntimeError(f"token refresh failed: {response.status_code} {response.text[:300]}")
    refreshed = response.json()
    token.update(refreshed)
    token["obtained_at"] = int(time.time())
    # Persisting the rotated access token is useful inside the ephemeral runner only.
    Path(token_path).write_text(json.dumps(token, indent=2))
    return token["access_token"]


def start_upload(token, metadata, file_size, mime_type):
    response = requests.post(
        UPLOAD_URL,
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": mime_type,
            "X-Upload-Content-Length": str(file_size),
        },
        json=metadata,
        timeout=60,
    )
    if response.status_code not in (200, 201):
        raise RuntimeError(f"could not start upload: {response.status_code} {response.text[:800]}")
    return response.headers["Location"]


def upload_file(upload_url, video_path, file_size, mime_type):
    position = 0
    failures = 0
    with open(video_path, "rb") as fh:
        while position < file_size:
            fh.seek(position)
            chunk = fh.read(CHUNK_SIZE)
            end = position + len(chunk) - 1
            response = requests.put(upload_url, headers={
                "Content-Type": mime_type,
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {position}-{end}/{file_size}",
            }, data=chunk, timeout=600)
            if response.status_code in (200, 201):
                return response.json()
            if response.status_code == 308:
                range_header = response.headers.get("Range")
                position = int(range_header.split("-")[-1]) + 1 if range_header else end + 1
                pct = position * 100 / file_size
                print(f"uploaded {position}/{file_size} bytes ({pct:.1f}%)", flush=True)
                failures = 0
                continue
            if response.status_code >= 500 and failures < 10:
                failures += 1
                time.sleep(min(10 * failures, 60))
                continue
            raise RuntimeError(f"upload failed at byte {position}: {response.status_code} {response.text[:800]}")
    raise RuntimeError("upload ended without a completion response")


def api_get_video(token, video_id):
    response = requests.get(API_VIDEOS, params={
        "part": "snippet,status,processingDetails,contentDetails", "id": video_id,
    }, headers={"Authorization": f"Bearer {token}"}, timeout=60)
    response.raise_for_status()
    return (response.json().get("items") or [{}])[0]


def set_thumbnail(token, video_id, thumbnail_path):
    path = Path(thumbnail_path)
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    response = requests.post(THUMBNAIL_URL, params={"videoId": video_id}, headers={
        "Authorization": f"Bearer {token}", "Content-Type": mime,
    }, data=path.read_bytes(), timeout=180)
    if response.status_code not in (200, 201):
        raise RuntimeError(f"thumbnail upload failed: {response.status_code} {response.text[:800]}")
    return response.json()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--metadata", required=True)
    ap.add_argument("--client-secret", required=True)
    ap.add_argument("--token", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--verify-seconds", type=int, default=300)
    args = ap.parse_args()

    root = Path.cwd()
    video_path = Path(args.video).resolve()
    meta = load_json(args.metadata)
    title = meta["title"]
    description = meta.get("description", "")
    tags = meta.get("tags", [])
    privacy = meta.get("privacy", "private")
    category_id = str(meta.get("category_id", "27"))
    file_size = video_path.stat().st_size
    mime_type = mimetypes.guess_type(str(video_path))[0] or "application/octet-stream"
    token = access_token(args.client_secret, args.token)
    metadata = {
        "snippet": {"title": title, "description": description, "tags": tags, "categoryId": category_id},
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
            "publicStatsViewable": True,
        },
    }
    upload_url = start_upload(token, metadata, file_size, mime_type)
    result = upload_file(upload_url, video_path, file_size, mime_type)
    video_id = result.get("id")
    if not video_id:
        raise RuntimeError(f"upload completion did not include a video id: {result}")

    thumbnail_result = None
    thumb = meta.get("thumbnail_path")
    if thumb:
        thumb_path = (root / thumb).resolve() if not Path(thumb).is_absolute() else Path(thumb)
        if thumb_path.exists():
            thumbnail_result = set_thumbnail(token, video_id, thumb_path)
        else:
            print(f"warning: thumbnail not found: {thumb_path}", flush=True)

    deadline = time.time() + args.verify_seconds
    item = api_get_video(token, video_id)
    while time.time() < deadline:
        status = item.get("status", {})
        processing = item.get("processingDetails", {})
        duration = item.get("contentDetails", {}).get("duration")
        if status.get("uploadStatus") == "processed" or processing.get("processingStatus") == "succeeded" or (duration and duration != "P0D"):
            break
        time.sleep(20)
        item = api_get_video(token, video_id)

    snippet = item.get("snippet", {})
    status = item.get("status", {})
    processing = item.get("processingDetails", {})
    output = {
        "id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "title": snippet.get("title", title),
        "description": snippet.get("description", description),
        "tags": snippet.get("tags", tags),
        "category_id": snippet.get("categoryId", category_id),
        "privacy": status.get("privacyStatus", privacy),
        "uploadStatus": status.get("uploadStatus"),
        "processingStatus": processing.get("processingStatus"),
        "duration": item.get("contentDetails", {}).get("duration"),
        "published_at": snippet.get("publishedAt"),
        "embeddable": status.get("embeddable"),
        "publicStatsViewable": status.get("publicStatsViewable"),
        "thumbnail_path": meta.get("thumbnail_path"),
        "thumbnail_set": bool(thumbnail_result),
        "thumbnail_result": thumbnail_result,
        "remote_upload": True,
    }
    write_json(args.output, output)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
