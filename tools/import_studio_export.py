"""Import a manually downloaded YouTube Studio analytics CSV as a fallback snapshot.

Studio column names vary by export type; this importer accepts common aliases and
keeps the source explicit in availability metadata. It never guesses missing values.

Example:
  python3 tools/import_studio_export.py studio.csv --start 2026-12-01 --end 2026-12-16
"""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

import learning_db

ALIASES = {
    "video": ["content", "video", "video id", "content id"],
    "title": ["video title", "title"],
    "views": ["views"],
    "impressions": ["impressions", "video thumbnail impressions"],
    "impressionClickThroughRate": ["impressions click-through rate (%)", "impressions click-through rate", "ctr (%)", "ctr"],
    "averageViewDuration": ["average view duration", "average view duration (seconds)"],
    "averageViewPercentage": ["average percentage viewed (%)", "average percentage viewed"],
    "estimatedMinutesWatched": ["watch time (hours)", "watch time (minutes)", "estimated minutes watched"],
    "subscribersGained": ["subscribers gained", "subscribers"],
    "likes": ["likes"],
    "comments": ["comments"],
    "shares": ["shares"],
    "shownInFeed": ["shown in feed"],
    "viewedVsSwipedAway": ["viewed (vs swiped away)", "viewed vs swiped away", "how many chose to view (%)"],
}


def norm_header(h):
    return re.sub(r"\s+", " ", h.strip().lower())


def canonical_key(header):
    h = norm_header(header)
    for canonical, aliases in ALIASES.items():
        if h in aliases:
            return canonical
    return None


def number(value):
    if value is None or str(value).strip() in {"", "-", "--"}:
        return None
    s = str(value).strip().replace(",", "").replace("%", "")
    if re.match(r"^\d+:\d+(:\d+)?$", s):  # mm:ss or hh:mm:ss duration
        parts = [float(x) for x in s.split(":")]
        sec = 0
        for p in parts:
            sec = sec * 60 + p
        return sec
    try:
        return float(s) if "." in s else int(s)
    except ValueError:
        return None


def video_id(value):
    s = str(value or "").strip()
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", s)
    return m.group(1) if m else s


def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    result = []
    for row in rows:
        mapped = {}
        for h, v in row.items():
            key = canonical_key(h or "")
            if key:
                mapped[key] = number(v) if key not in {"video", "title"} else v
        if mapped.get("video"):
            mapped["video"] = video_id(mapped["video"])
            # Studio watch-time export is commonly hours; the column alias tells us which unit it was.
            for h, v in row.items():
                if norm_header(h or "") == "watch time (hours)" and mapped.get("estimatedMinutesWatched") is not None:
                    mapped["estimatedMinutesWatched"] *= 60
                    break
            result.append(mapped)
    return result


def import_export(csv_path, start, end, snapshot_date=None, db_path=None):
    rows = load_csv(csv_path)
    snapshot_date = snapshot_date or str(date.today())
    conn = learning_db.connect(db_path)
    count = 0
    for row in rows:
        metrics = {k: v for k, v in row.items() if k not in {"video", "title"} and v is not None}
        if not metrics:
            continue
        learning_db.upsert_video(conn, {"video_id": row["video"], "title": row.get("title")})
        learning_db.upsert_snapshot(conn, row["video"], snapshot_date, start, end, metrics,
                                    {"source": "youtube_studio_csv", "file": str(csv_path)})
        count += 1
    conn.commit(); conn.close()
    return count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--snapshot-date")
    ap.add_argument("--db")
    args = ap.parse_args()
    n = import_export(args.csv, args.start, args.end, args.snapshot_date, args.db)
    print(f"imported {n} video rows into {args.db or learning_db.DB_PATH}")


if __name__ == "__main__":
    main()
