"""Compute accurate YouTube chapters from a production manifest and patch the video.

This closes the stale-timestamp loop: chapters are derived from encoded scene timestamps,
never guessed before rendering. The YouTube update touches only snippet metadata and
preserves the existing title/tags/category; it never sends a privacy-only status update.
"""
import argparse
import json
import re
import time
from pathlib import Path

import requests

import remote_youtube_upload

API_VIDEOS = "https://www.googleapis.com/youtube/v3/videos"


def fmt_timestamp(seconds):
    seconds = int(seconds // 1)
    return f"{seconds // 60}:{seconds % 60:02d}"


def load_manifest(workdir: Path):
    return json.loads((workdir / "production-manifest.json").read_text())


def chapter_candidates(manifest):
    scenes = manifest.get("scenes", [])
    by_id = {scene["scene_id"]: scene for scene in scenes}
    candidates = []

    def add(scene_id, label, priority=50):
        scene = by_id.get(scene_id)
        if scene:
            candidates.append({
                "start_s": float(scene["start_s"]),
                "label": label,
                "scene_id": scene_id,
                "priority": priority,
            })

    add("intro-hook", "Start — prediction challenge", 0)
    if not candidates and "intro" in by_id:
        add("intro", "Start", 0)
    else:
        add("intro", "Orientation", 20)

    question_numbers = sorted({
        int(scene["question_number"]) for scene in scenes
        if scene.get("question_number") is not None
    })
    mcq_numbers = [n for n in question_numbers if f"q{n:02d}-read" in by_id]
    structured_numbers = [n for n in question_numbers if f"s{n}-read" in by_id]

    if mcq_numbers:
        first = mcq_numbers[0]
        add(f"q{first:02d}-read", f"Question {first}", 10)
        for n in mcq_numbers:
            if n != first and n % 5 == 0:
                add(f"q{n:02d}-read", f"Question {n}", 30)
    add("bonus-read", "Bonus challenge", 35)
    add("sec-b", "Section B structured questions", 40)
    for n in structured_numbers:
        add(f"s{n}-read", f"Question {n}", 45)
    add("outro", "Final score challenge", 90)

    # Exact zero first, then chronological. If two cards are closer than YouTube's
    # ten-second minimum chapter length, keep the higher-priority/more useful card.
    candidates.sort(key=lambda x: (x["start_s"], x["priority"]))
    filtered = []
    for item in candidates:
        if not filtered:
            filtered.append(item)
            continue
        if item["start_s"] - filtered[-1]["start_s"] >= 10:
            filtered.append(item)
        elif item["priority"] > filtered[-1]["priority"]:
            filtered[-1] = item
    if filtered and filtered[0]["start_s"] != 0:
        filtered.insert(0, {"start_s": 0.0, "label": "Start", "scene_id": "start", "priority": 0})
    return filtered


def chapters_text(candidates):
    return "\n".join(f"{fmt_timestamp(item['start_s'])} {item['label']}" for item in candidates)


def replace_chapter_block(description: str, chapters: str):
    block = f"CHAPTERS\n{chapters}"
    if re.search(r"CHAPTERS\n.*?(?=\n\nMEDIA CREDITS|\Z)", description, flags=re.S):
        return re.sub(r"CHAPTERS\n.*?(?=\n\nMEDIA CREDITS|\Z)", block, description, flags=re.S)
    if "\n\nMEDIA CREDITS" in description:
        return description.replace("\n\nMEDIA CREDITS", f"\n\n{block}\n\nMEDIA CREDITS", 1)
    return description.rstrip() + "\n\n" + block + "\n"


def update_local_files(workdir: Path, chapters: str):
    (workdir / "chapters.txt").write_text(chapters + "\n")
    meta_path = workdir / "upload-metadata.json"
    if not meta_path.exists():
        return None
    meta = json.loads(meta_path.read_text())
    meta["description"] = replace_chapter_block(meta.get("description", ""), chapters)
    meta_path.write_text(json.dumps(meta, indent=2))
    (workdir / "upload-description.txt").write_text(meta["description"])
    return meta["description"]


def api_request(method, url, token, retries=5, **kwargs):
    headers = kwargs.pop("headers", {})
    headers = {"Authorization": f"Bearer {token}", **headers}
    kwargs.setdefault("timeout", 60)
    last_error = None
    for attempt in range(retries):
        try:
            response = requests.request(method, url, headers=headers, **kwargs)
            if response.status_code < 500:
                return response
            last_error = RuntimeError(f"HTTP {response.status_code}: {response.text[:200]}")
        except requests.RequestException as exc:
            last_error = exc
        time.sleep(min(4 * (attempt + 1), 20))
    raise RuntimeError(f"YouTube API request failed after retries: {last_error}")


def patch_youtube_description(video_id, description, client_secret, token_path):
    token = remote_youtube_upload.access_token(client_secret, token_path)
    response = api_request("GET", API_VIDEOS, token, params={"part": "snippet", "id": video_id})
    response.raise_for_status()
    items = response.json().get("items") or []
    if not items:
        raise RuntimeError(f"video not found while patching chapters: {video_id}")
    snippet = items[0].get("snippet", {})
    body = {
        "id": video_id,
        "snippet": {
            key: snippet.get(key)
            for key in ["title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage"]
            if snippet.get(key) is not None
        },
    }
    body["snippet"]["description"] = description
    response = api_request(
        "PUT", API_VIDEOS, token,
        params={"part": "snippet"}, json=body,
        headers={"Content-Type": "application/json"},
    )
    if response.status_code != 200:
        raise RuntimeError(f"chapter patch failed: {response.status_code} {response.text[:500]}")
    time.sleep(1)
    verify = api_request("GET", API_VIDEOS, token, params={"part": "snippet", "id": video_id})
    verify.raise_for_status()
    actual = (verify.json().get("items") or [{}])[0].get("snippet", {}).get("description", "")
    # YouTube normalizes descriptions: trailing newlines are stripped server-side,
    # so exact equality false-negatives on otherwise successful patches.
    return actual.rstrip("\n") == description.rstrip("\n"), actual


def update(workdir, video_id=None, client_secret=None, token_path=None, patch_api=True):
    workdir = Path(workdir)
    manifest = load_manifest(workdir)
    video_id = video_id or manifest.get("video_id")
    candidates = chapter_candidates(manifest)
    chapters = chapters_text(candidates)
    description = update_local_files(workdir, chapters)
    result = {
        "video_id": video_id,
        "chapters": chapters,
        "chapter_count": len(candidates),
        "minimum_spacing_enforced": True,
        "local_files_updated": True,
        "api_patch_attempted": False,
    }
    if patch_api and video_id and description and client_secret and token_path:
        result["api_patch_attempted"] = True
        verified, _actual = patch_youtube_description(video_id, description, client_secret, token_path)
        result["api_patch_verified"] = verified
        if not verified:
            raise RuntimeError("YouTube chapter patch was accepted but verification differed")
    out = workdir / "chapter-update.json"
    out.write_text(json.dumps(result, indent=2))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("workdir")
    ap.add_argument("--video-id")
    ap.add_argument("--client-secret")
    ap.add_argument("--token")
    ap.add_argument("--no-api", action="store_true")
    args = ap.parse_args()
    result = update(
        args.workdir,
        video_id=args.video_id,
        client_secret=args.client_secret,
        token_path=args.token,
        patch_api=not args.no_api,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
