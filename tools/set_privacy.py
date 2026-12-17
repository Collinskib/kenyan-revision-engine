"""Update YouTube video privacy through the authorized uploader credentials."""
import argparse
import sys

import requests

sys.path.insert(0, "/home/collins/Documents/youtube-uploader")
import upload_video


def get_status(video_id, token=None):
    token = token or upload_video.access_token()
    response = requests.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "status", "id": video_id},
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    )
    response.raise_for_status()
    items = response.json().get("items") or []
    if not items:
        raise RuntimeError(f"video not found or not accessible: {video_id}")
    return items[0].get("status") or {}


def set_privacy(video_id, privacy):
    if privacy not in {"private", "unlisted", "public"}:
        raise SystemExit("privacy must be private, unlisted or public")
    token = upload_video.access_token()
    current = get_status(video_id, token)
    status = {
        "privacyStatus": privacy,
        "embeddable": current.get("embeddable", True),
        "publicStatsViewable": current.get("publicStatsViewable", True),
        "selfDeclaredMadeForKids": current.get("selfDeclaredMadeForKids", current.get("madeForKids", False)),
    }
    response = requests.put(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "status"},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"id": video_id, "status": status},
        timeout=60,
    )
    if response.status_code not in (200, 204):
        raise RuntimeError(f"privacy update failed: {response.status_code} {response.text[:1000]}")
    return response.json() if response.text else {"id": video_id, "privacyStatus": privacy}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_id")
    ap.add_argument("privacy", choices=["private", "unlisted", "public"])
    args = ap.parse_args()
    print(set_privacy(args.video_id, args.privacy))


if __name__ == "__main__":
    main()
