"""Simple HTML dashboard for Shorts production and performance."""
import argparse
import html
import json
from datetime import date
from pathlib import Path

import learning_db

ROOT = Path(__file__).resolve().parent.parent


def rows(db_path=None):
    conn = learning_db.connect(db_path)
    out = [dict(r) for r in conn.execute("""
      SELECT s.*, p.metrics_json FROM shorts_content s
      LEFT JOIN performance_snapshots p ON p.video_id=s.youtube_id
        AND p.id=(SELECT MAX(id) FROM performance_snapshots WHERE video_id=s.youtube_id)
      ORDER BY s.created_at DESC
    """)]
    conn.close()
    return out


def generate(db_path=None):
    data = rows(db_path)
    def esc(x): return html.escape(str(x or ""))
    trs = []
    for r in data:
        metrics = json.loads(r["metrics_json"]) if r.get("metrics_json") else {}
        trs.append("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in [
            r.get("content_id"), r.get("format"), f"G{r.get('grade')} {r.get('subject')}", r.get("status"),
            r.get("youtube_id"), metrics.get("views"), metrics.get("engagedViews"),
            metrics.get("averageViewDuration"), metrics.get("averageViewPercentage"), metrics.get("subscribersGained")
        ]) + "</tr>")
    html_doc = f"""<!doctype html><meta charset=utf-8><title>Shorts Dashboard</title>
<style>body{{font-family:system-ui;background:#101722;color:#eef4ff;margin:32px}}td,th{{border:1px solid #334;padding:7px}}table{{border-collapse:collapse}}h1{{color:white}}</style>
<h1>Shorts performance dashboard</h1><p>Generated {date.today()} · {len(data)} Shorts tracked</p>
<table><tr><th>Content</th><th>Format</th><th>Audience</th><th>Status</th><th>YouTube</th><th>Views</th><th>Engaged</th><th>Avg sec</th><th>Avg %</th><th>Subs</th></tr>{''.join(trs)}</table>
<p><b>Unavailable in query API:</b> shown in feed and viewed vs swiped away. Import those from YouTube Studio CSV when needed.</p>"""
    out = ROOT / "data/shorts/dashboard.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_doc)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    args = ap.parse_args()
    print(generate(args.db))


if __name__ == "__main__":
    main()
