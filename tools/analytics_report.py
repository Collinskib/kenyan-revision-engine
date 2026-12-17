"""YouTube Analytics ingestion for the permanent learning loop.

Usage:
  python3 tools/analytics_report.py [--days 28] [--retention-video VIDEO_ID]

Writes data/analytics/<end-date>.json and persists snapshots/scene-mapped
retention points into data/learning.sqlite. Missing or unsupported metrics are
recorded as unavailable; they are never fabricated.
"""
import argparse
import json
import time
from datetime import date, timedelta
from pathlib import Path

import requests

import learning_db

BASE = Path("/home/collins/Documents/youtube-uploader")
ROOT = Path(__file__).resolve().parent.parent
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
DATA_API = "https://www.googleapis.com/youtube/v3"

CORE_METRICS = "views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained,subscribersLost"
CORE_FALLBACK = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage"
DISCOVERY_METRICS = "impressions,impressionClickThroughRate"


def access_token():
    token = json.loads((BASE / "token.json").read_text())
    client = json.loads((BASE / "client_secret.json").read_text())["installed"]
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": client["client_id"], "client_secret": client["client_secret"],
        "refresh_token": token["refresh_token"], "grant_type": "refresh_token"}, timeout=30)
    tok = {**token, **r.json()}
    (BASE / "token.json").write_text(json.dumps(tok, indent=2))
    return tok["access_token"]


def get_json(url, H, tries=4):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200:
                return r.json(), None
            err = f"HTTP {r.status_code}: {r.text[:160]}"
            if r.status_code in (400, 401, 403, 404):
                break
        except Exception as e:
            err = str(e)[:160]
        time.sleep(2 + i)
    return None, err


def report_query(H, start, end, metrics, dimensions=None, extra=""):
    dim = f"&dimensions={dimensions}" if dimensions else ""
    url = (f"{ANALYTICS}?ids=channel==MINE&startDate={start}&endDate={end}"
           f"&metrics={metrics}{dim}{extra}")
    return get_json(url, H)


def rows_as_dicts(payload):
    if not payload:
        return []
    cols = [c["name"] for c in payload.get("columnHeaders", [])]
    return [dict(zip(cols, row)) for row in payload.get("rows", [])]


def merge_metric_rows(videos, rows, skip={"video"}):
    by_id = {v.get("video"): v for v in videos}
    for row in rows:
        vid = row.get("video")
        if vid not in by_id:
            by_id[vid] = {"video": vid}
        for k, val in row.items():
            if k not in skip:
                by_id[vid][k] = val
    return list(by_id.values())


def collect_video_metrics(H, start, end):
    availability = {}
    core, err = report_query(H, start, end, CORE_METRICS, "video", "&sort=-views&maxResults=200")
    if core is None:
        availability["extended_engagement"] = err
        core, err2 = report_query(H, start, end, CORE_FALLBACK, "video", "&sort=-views&maxResults=200")
        availability["core_fallback_error"] = err2 if core is None else "not-used"
    videos = merge_metric_rows([], rows_as_dicts(core))

    discovery, err = report_query(H, start, end, DISCOVERY_METRICS, "video", "&sort=-impressions&maxResults=200")
    if discovery is None:
        availability["discovery"] = err
    else:
        videos = merge_metric_rows(videos, rows_as_dicts(discovery))

    traffic, traffic_errors = collect_traffic_per_video(H, start, end, [v.get("video") for v in videos if v.get("video")])
    if traffic_errors:
        availability["traffic_sources"] = traffic_errors
    by_id = {v.get("video"): v for v in videos}
    for vid, rows in traffic.items():
        by_id.setdefault(vid, {"video": vid})["traffic_sources"] = [
            {"source": r.get("insightTrafficSourceType"), "views": r.get("views"),
             "estimatedMinutesWatched": r.get("estimatedMinutesWatched")} for r in rows]
    videos = list(by_id.values())
    return videos, availability


def collect_titles(H):
    ch, err = get_json(f"{DATA_API}/channels?part=contentDetails&mine=true", H)
    if not ch:
        return {}, err
    uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    titles = {}
    token = ""
    while True:
        page = f"&pageToken={token}" if token else ""
        pl, err = get_json(f"{DATA_API}/playlistItems?part=snippet&playlistId={uploads}&maxResults=50{page}", H)
        if not pl:
            return titles, err
        for it in pl.get("items", []):
            sn = it.get("snippet", {})
            rid = sn.get("resourceId", {})
            if rid.get("videoId"):
                titles[rid["videoId"]] = sn.get("title", "?")
        token = pl.get("nextPageToken")
        if not token:
            break
    return titles, None


def collect_lifetime_stats(H, video_ids):
    """Data API lifetime public statistics, kept separate from Analytics API period metrics."""
    stats = {}
    if not video_ids:
        return stats, None
    for i in range(0, len(video_ids), 50):
        ids = ",".join(video_ids[i:i+50])
        payload, err = get_json(f"{DATA_API}/videos?part=statistics&id={ids}", H)
        if not payload:
            return stats, err
        for item in payload.get("items", []):
            st = item.get("statistics", {})
            stats[item.get("id")] = {
                "lifetimeViews": int(st.get("viewCount", 0)),
                "lifetimeLikes": int(st.get("likeCount", 0)),
                "lifetimeComments": int(st.get("commentCount", 0)),
            }
    return stats, None


def collect_traffic_per_video(H, start, end, video_ids, max_videos=10):
    """Traffic-source report filtered one video at a time (video is not a valid traffic dimension)."""
    grouped, errors = {}, {}
    for vid in video_ids[:max_videos]:
        payload, err = report_query(H, start, end, "views,estimatedMinutesWatched",
                                    "insightTrafficSourceType", f"&filters=video=={vid}")
        if payload is None:
            errors[vid] = err
            continue
        grouped[vid] = rows_as_dicts(payload)
    return grouped, errors


def collect_retention(H, video_id):
    # Official audience-retention report: ratio dimension + watch ratio/relative performance metrics.
    return report_query(
        H, "2008-07-01", date.today(), "audienceWatchRatio,relativeRetentionPerformance,startedWatching,stoppedWatching",
        "elapsedVideoTimeRatio", f"&filters=video=={video_id}")


def persist_report(out, db_path=None):
    conn = learning_db.connect(db_path)
    for v in out.get("videos", []):
        vid = v.get("video")
        if not vid:
            continue
        metrics = dict(v)
        title = metrics.pop("title", None)
        if title:
            learning_db.upsert_video(conn, {"video_id": vid, "title": title})
        learning_db.upsert_snapshot(conn, vid, out["date"], out["window"][0], out["window"][1], metrics,
                                    out.get("availability", {}))
    conn.commit()
    conn.close()


def persist_retention(conn, video_id, snapshot_date, rows):
    duration_row = conn.execute("SELECT duration_s FROM videos WHERE video_id=?", (video_id,)).fetchone()
    duration = duration_row["duration_s"] if duration_row and duration_row["duration_s"] else None
    count = 0
    for row in rows:
        try:
            ratio = float(row.get("elapsedVideoTimeRatio"))
        except (TypeError, ValueError):
            continue
        elapsed = ratio * duration if duration else None
        learning_db.upsert_retention_point(
            conn, video_id, snapshot_date, ratio, elapsed,
            row.get("audienceWatchRatio"), row.get("relativeRetentionPerformance"),
            row.get("startedWatching"), row.get("stoppedWatching"))
        count += 1
    conn.commit()
    return count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--retention-video")
    ap.add_argument("--db")
    args = ap.parse_args()
    at = access_token()
    H = {"Authorization": f"Bearer {at}"}
    end = date.today()
    start = end - timedelta(days=args.days)
    videos, availability = collect_video_metrics(H, start, end)
    titles, title_err = collect_titles(H)
    if title_err:
        availability["titles"] = title_err
    # Keep zero-activity uploads visible using Data API lifetime counters, but label them as lifetime
    # rather than pretending they are Analytics API period metrics.
    known_ids = list(titles.keys())
    lifetime, lifetime_err = collect_lifetime_stats(H, known_ids)
    if lifetime_err:
        availability["lifetime_stats"] = lifetime_err
    by_id = {v.get("video"): v for v in videos if v.get("video")}
    for vid, stats in lifetime.items():
        row = by_id.setdefault(vid, {"video": vid})
        row.update(stats)
    videos = list(by_id.values())
    for v in videos:
        v["title"] = titles.get(v.get("video"), "?")
    videos.sort(key=lambda v: v.get("lifetimeViews", v.get("views", 0) or 0), reverse=True)
    out = {"date": str(end), "window": [str(start), str(end)], "availability": availability, "videos": videos}
    (ROOT / "data/analytics").mkdir(exist_ok=True)
    path = ROOT / f"data/analytics/{end}.json"
    path.write_text(json.dumps(out, indent=2))
    persist_report(out, args.db)

    print(f"{'views':>6} {'life':>5} {'avg%':>5} {'avgsec':>7} {'ctr':>5}  title")
    for v in videos:
        ctr = v.get("impressionClickThroughRate")
        print(f"{v.get('views',0) or 0:>6} {v.get('lifetimeViews',0) or 0:>5} {round(v.get('averageViewPercentage',0) or 0,1):>5} "
              f"{round(v.get('averageViewDuration',0) or 0,1):>7} "
              f"{round(ctr,2) if isinstance(ctr,(int,float)) else '-':>5}  {v.get('title','?')[:50]}")

    if args.retention_video:
        retention_targets = [x.strip() for x in args.retention_video.split(",") if x.strip()]
        retention_errors = {}
        for target in retention_targets:
            payload, err = collect_retention(H, target)
            if payload is None:
                print(f"retention unavailable for {target}:", err)
                retention_errors[target] = err
                continue
            rows = rows_as_dicts(payload)
            conn = learning_db.connect(args.db)
            n = persist_retention(conn, target, str(end), rows)
            conn.close()
            print(f"retention points stored: {n} for {target}")
        if retention_errors:
            availability["audience_retention"] = retention_errors
            path.write_text(json.dumps(out, indent=2))
    print("\nwritten:", path)
    print("database:", args.db or learning_db.DB_PATH)
    if not videos:
        print("note: API returned no per-video rows for this reporting window; nothing was fabricated.")


if __name__ == "__main__":
    main()
