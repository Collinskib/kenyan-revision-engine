"""Collect Shorts performance into the shared learning database.

The Analytics API supports normal engagement metrics for Shorts, but YouTube's
feed-specific "shown in feed" and "viewed vs swiped away" metrics are Studio
surface metrics rather than query-API metrics. Those are explicitly recorded as
unavailable and can be supplied through tools/import_studio_export.py.
"""
import argparse
import json
from datetime import date, timedelta

import learning_db
from analytics_report import access_token, report_query, rows_as_dicts

SHORTS_CORE = "views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained,subscribersLost"
STUDIO_ONLY = ["shownInFeed", "viewedVsSwipedAway"]


def collect_for_shorts(db_path=None, days=28):
    conn = learning_db.connect(db_path)
    shorts = [dict(r) for r in conn.execute("SELECT * FROM shorts_content WHERE youtube_id IS NOT NULL")]
    conn.close()
    if not shorts:
        return {"videos": [], "availability": {"shorts": "no uploaded shorts registered"}}

    H = {"Authorization": f"Bearer {access_token()}"}
    end = date.today(); start = end - timedelta(days=days)
    out = {"date": str(end), "window": [str(start), str(end)], "videos": [],
           "availability": {m: "unavailable-in-youtube-analytics-query-api-use-youtube-studio-export" for m in STUDIO_ONLY}}
    conn = learning_db.connect(db_path)
    for short in shorts:
        vid = short["youtube_id"]
        payload, err = report_query(H, start, end, SHORTS_CORE, None, f"&filters=video=={vid}")
        if payload is None:
            out["availability"][vid] = err
            continue
        rows = rows_as_dicts(payload)
        metrics = rows[0] if rows else {}
        metrics.update({
            "shorts_content_id": short["content_id"],
            "format": short["format"],
            "subject": short["subject"],
            "grade": short["grade"],
        })
        out["videos"].append({"video": vid, **metrics})
        learning_db.upsert_video(conn, {"video_id": vid, "title": short["content_id"], "video_type": "short",
                                        "duration_s": None, "subject": short["subject"], "grade": short["grade"]})
        learning_db.upsert_snapshot(conn, vid, str(end), str(start), str(end), metrics, out["availability"])
    conn.commit(); conn.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--db")
    args = ap.parse_args()
    print(json.dumps(collect_for_shorts(args.db, args.days), indent=2))


if __name__ == "__main__":
    main()
