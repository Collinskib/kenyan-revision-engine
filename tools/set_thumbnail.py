"""Set a YouTube video thumbnail through the authorized uploader credentials."""
import argparse
import sys
from pathlib import Path

import requests

sys.path.insert(0, "/home/collins/Documents/youtube-uploader")
import upload_video


def set_thumbnail(video_id, image_path):
    image_path = Path(image_path)
    if not image_path.exists():
        raise SystemExit(f"thumbnail not found: {image_path}")
    token = upload_video.access_token()
    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    response = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
        params={"videoId": video_id},
        headers={"Authorization": f"Bearer {token}", "Content-Type": mime},
        data=image_path.read_bytes(),
        timeout=120,
    )
    if response.status_code not in (200, 201):
        raise RuntimeError(f"thumbnail upload failed: {response.status_code} {response.text[:1000]}")
    return response.json()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_id")
    ap.add_argument("image")
    args = ap.parse_args()
    print(set_thumbnail(args.video_id, args.image))


if __name__ == "__main__":
    main()
