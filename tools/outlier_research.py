"""YouTube outlier research engine — yt-dlp discovery, enrichment, snapshots, scoring.

Implements the intelligence-foundation layer of the 2026-12-19 CBC-hub strategy:
cheap broad discovery via yt-dlp ytsearch, detailed enrichment for promising videos,
historical snapshots for view velocity, and percentile-composite outlier scoring.

Tables live in data/research.sqlite (separate from learning.sqlite so the existing
competitive-intelligence pipeline is untouched).

Usage:
  python3 tools/outlier_research.py discover [--max-per-query 25] [--queries-file research-queries.json]
  python3 tools/outlier_research.py enrich [--limit 60]
  python3 tools/outlier_research.py score
  python3 tools/outlier_research.py transcripts [--top 10]
  python3 tools/outlier_research.py report [--min-score 65]
"""
import argparse
import json
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "research.sqlite"
YTDLP = str(ROOT / ".venv" / "bin" / "yt-dlp")
if not Path(YTDLP).exists():
    YTDLP = "yt-dlp"

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_queries (
  query TEXT, grp TEXT, ran_at TEXT,
  PRIMARY KEY (query, ran_at)
);
CREATE TABLE IF NOT EXISTS research_videos (
  video_id TEXT PRIMARY KEY,
  title TEXT, channel TEXT, channel_id TEXT, channel_url TEXT,
  duration_s REAL, upload_date TEXT,
  view_count INTEGER, like_count INTEGER, comment_count INTEGER,
  channel_follower_count INTEGER,
  tags_json TEXT, description TEXT, chapters_json TEXT,
  first_seen TEXT, enriched_at TEXT, queries_json TEXT
);
CREATE TABLE IF NOT EXISTS research_snapshots (
  video_id TEXT, taken_at TEXT, view_count INTEGER, like_count INTEGER,
  PRIMARY KEY (video_id, taken_at)
);
CREATE TABLE IF NOT EXISTS research_scores (
  video_id TEXT PRIMARY KEY, scored_at TEXT,
  vsr REAL, adv REAL, chan_ratio REAL, engagement REAL,
  composite REAL, details_json TEXT
);
CREATE TABLE IF NOT EXISTS research_transcripts (
  video_id TEXT PRIMARY KEY, fetched_at TEXT, kind TEXT, text TEXT
);
"""


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA busy_timeout=60000')
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def now():
    return datetime.now(timezone.utc).isoformat()


def run_ytdlp(args, timeout=300):
    proc = subprocess.run([YTDLP] + args, capture_output=True, text=True, timeout=timeout)
    return proc


def load_queries(path):
    data = json.loads(Path(path).read_text())
    out = []
    for grp, qs in data["groups"].items():
        for q in qs:
            out.append((grp, q))
    return out


def discover(args):
    conn = connect()
    pairs = load_queries(args.queries_file)
    total_new = 0
    for grp, query in pairs:
        stamp = now()
        proc = run_ytdlp([f"ytsearch{args.max_per_query}:{query}", "--flat-playlist", "--dump-json"])
        if proc.returncode != 0:
            print(f"[warn] search failed for {query!r}: {proc.stderr[-200:]}", file=sys.stderr)
            continue
        conn.execute("INSERT OR REPLACE INTO research_queries (query, grp, ran_at) VALUES (?,?,?)",
                     (query, grp, stamp))
        n = 0
        for line in proc.stdout.splitlines():
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            vid = d.get("id")
            if not vid or d.get("_type") not in (None, "video", "url"):
                continue
            row = conn.execute("SELECT queries_json FROM research_videos WHERE video_id=?", (vid,)).fetchone()
            if row:
                qs = set(json.loads(row["queries_json"] or "[]"))
                if query not in qs:
                    qs.add(query)
                    conn.execute("UPDATE research_videos SET queries_json=? WHERE video_id=?",
                                 (json.dumps(sorted(qs)), vid))
                continue
            conn.execute(
                "INSERT OR IGNORE INTO research_videos "
                "(video_id, title, channel, channel_id, channel_url, duration_s, view_count, first_seen, queries_json) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (vid, d.get("title"), d.get("channel"), d.get("channel_id"), d.get("channel_url"),
                 d.get("duration"), d.get("view_count"), stamp, json.dumps([query])))
            n += 1
        total_new += n
        conn.commit()
        print(f"[{grp}] {query!r}: {n} new videos", flush=True)
        time.sleep(args.delay)
    conn.commit()
    print(f"discover done: {total_new} new videos total")


def enrich(args):
    """Pull full metadata for videos missing it; snapshot view counts for velocity."""
    conn = connect()
    # Kenyan-niche first: global mega-hits (Math Antics etc.) are weak outlier evidence
    rows = conn.execute(
        "SELECT video_id FROM research_videos WHERE enriched_at IS NULL"
        " ORDER BY (CASE WHEN lower(COALESCE(title,'')) LIKE '%kenya%' OR lower(COALESCE(title,'')) LIKE '%cbc%'"
        "   OR lower(COALESCE(title,'')) LIKE '%kjsea%' OR lower(COALESCE(title,'')) LIKE '%cbe%' THEN 0 ELSE 1 END),"
        " view_count DESC LIMIT ?",
        (args.limit,)).fetchall()
    # Also re-snapshot already-enriched videos for velocity tracking
    snap_rows = conn.execute(
        "SELECT video_id FROM research_videos WHERE enriched_at IS NOT NULL").fetchall()
    stamp = now()
    for r in snap_rows:
        v = conn.execute("SELECT view_count, like_count FROM research_videos WHERE video_id=?",
                         (r["video_id"],)).fetchone()
        if v and v["view_count"] is not None:
            conn.execute("INSERT OR REPLACE INTO research_snapshots VALUES (?,?,?,?)",
                         (r["video_id"], stamp, v["view_count"], v["like_count"]))
    for r in rows:
        vid = r["video_id"]
        proc = run_ytdlp(["--skip-download", "--dump-single-json",
                          f"https://www.youtube.com/watch?v={vid}"], timeout=120)
        if proc.returncode != 0:
            print(f"[warn] enrich failed {vid}: {proc.stderr[-150:]}", file=sys.stderr)
            continue
        try:
            d = json.loads(proc.stdout)
        except json.JSONDecodeError:
            continue
        conn.execute(
            "UPDATE research_videos SET title=?, channel=?, channel_id=?, channel_url=?, duration_s=?,"
            " upload_date=?, view_count=?, like_count=?, comment_count=?, channel_follower_count=?,"
            " tags_json=?, description=?, chapters_json=?, enriched_at=? WHERE video_id=?",
            (d.get("title"), d.get("channel"), d.get("channel_id"), d.get("channel_url"),
             d.get("duration"), d.get("upload_date"), d.get("view_count"), d.get("like_count"),
             d.get("comment_count"), d.get("channel_follower_count"),
             json.dumps(d.get("tags") or []), (d.get("description") or "")[:4000],
             json.dumps(d.get("chapters") or []), stamp, vid))
        conn.execute("INSERT OR REPLACE INTO research_snapshots VALUES (?,?,?,?)",
                     (vid, stamp, d.get("view_count"), d.get("like_count")))
        conn.commit()
        print(f"enriched {vid}: {d.get('title','')[:60]} | views {d.get('view_count')} | subs {d.get('channel_follower_count')}", flush=True)
        time.sleep(args.delay)
    conn.commit()
    print(f"enrich done: {len(rows)} videos")


def _percentile_ranks(values):
    """Map values to 0-100 percentile ranks."""
    order = sorted(range(len(values)), key=lambda i: (values[i] is None, values[i] or 0))
    ranks = [0.0] * len(values)
    n = len(order)
    for pos, idx in enumerate(order):
        if values[idx] is None:
            ranks[idx] = 0.0
        else:
            ranks[idx] = 100.0 * pos / max(1, n - 1)
    return ranks


def score(args):
    """Composite outlier score: 0.35*P(OR) + 0.25*P(VSR) + 0.20*P(ADV) + 0.10*P(ER) + 0.10*P(K)."""
    conn = connect()
    rows = conn.execute(
        "SELECT * FROM research_videos WHERE enriched_at IS NOT NULL AND view_count IS NOT NULL").fetchall()
    if not rows:
        print("no enriched videos yet — run enrich first")
        return

    # Channel median views across our dataset
    chan_views = {}
    for r in rows:
        chan_views.setdefault(r["channel_id"] or r["channel"] or "?", []).append(r["view_count"])
    chan_median = {c: sorted(v)[len(v) // 2] or 1 for c, v in chan_views.items()}

    KENYA_TERMS = ["kenya", "cbc", "cbe", "kjsea", "kpsea", "knec", "grade 4", "grade 5",
                   "grade 6", "grade 7", "grade 8", "grade 9", "junior secondary", "junior school"]

    today = datetime.now(timezone.utc).date()
    recs = []
    for r in rows:
        views = r["view_count"] or 0
        subs = r["channel_follower_count"] or 0
        try:
            up = datetime.strptime(r["upload_date"], "%Y%m%d").date() if r["upload_date"] else today
        except ValueError:
            up = today
        age_days = max(1, (today - up).days)
        vsr = views / max(1, subs) if subs else None  # None when subs hidden
        adv = views / age_days
        chan = r["channel_id"] or r["channel"] or "?"
        # channel-relative ratio needs >2 videos of that channel in dataset; else use views/median fallback
        chan_ratio = views / max(1, chan_median.get(chan, 1))
        likes = r["like_count"] or 0
        comments = r["comment_count"] or 0
        engagement = (likes + 3 * comments) / max(1, views)
        text = ((r["title"] or "") + " " + (r["description"] or "")[:500]).lower()
        k = 1.0 if any(t in text for t in KENYA_TERMS) else 0.0
        # 'cbc' collides with complete-blood-count medical content — exclude it
        if any(t in text for t in ("blood", "urdu", "hematology", "haematology", "medical", "lab test")):
            k = 0.0
        # velocity from snapshots when 2+ exist
        snaps = conn.execute(
            "SELECT taken_at, view_count FROM research_snapshots WHERE video_id=? ORDER BY taken_at",
            (r["video_id"],)).fetchall()
        velocity = None
        if len(snaps) >= 2:
            t0, v0 = snaps[0]
            t1, v1 = snaps[-1]
            try:
                dt = (datetime.fromisoformat(t1) - datetime.fromisoformat(t0)).total_seconds() / 86400
                if dt >= 1 and v1 is not None and v0 is not None:
                    velocity = (v1 - v0) / dt
            except Exception:
                pass
        if velocity is not None:
            adv = max(adv, velocity)
        medical = any(t in text for t in ("blood", "urdu", "hematology", "haematology", "medical", "lab test"))
        recs.append({"video_id": r["video_id"], "vsr": vsr, "adv": adv, "chan_ratio": chan_ratio,
                     "engagement": engagement, "kenya": k, "title": r["title"], "medical": medical})

    p_or = _percentile_ranks([r["chan_ratio"] for r in recs])
    p_vsr = _percentile_ranks([r["vsr"] for r in recs])
    p_adv = _percentile_ranks([r["adv"] for r in recs])
    p_er = _percentile_ranks([r["engagement"] for r in recs])
    stamp = now()
    for i, r in enumerate(recs):
        composite = (0.35 * p_or[i] + 0.25 * p_vsr[i] + 0.20 * p_adv[i]
                     + 0.10 * p_er[i] + 0.10 * 100.0 * r["kenya"])
        if r.get("medical"):
            composite *= 0.3
        conn.execute(
            "INSERT OR REPLACE INTO research_scores (video_id, scored_at, vsr, adv, chan_ratio, engagement, composite, details_json)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (r["video_id"], stamp, r["vsr"], r["adv"], r["chan_ratio"], r["engagement"], composite,
             json.dumps({"p_or": p_or[i], "p_vsr": p_vsr[i], "p_adv": p_adv[i], "p_er": p_er[i],
                         "kenya": r["kenya"], "title": r["title"]})))
    conn.commit()
    print(f"scored {len(recs)} videos")


def transcripts(args):
    conn = connect()
    rows = conn.execute(
        "SELECT s.video_id FROM research_scores s LEFT JOIN research_transcripts t ON t.video_id=s.video_id"
        " WHERE t.video_id IS NULL ORDER BY s.composite DESC LIMIT ?", (args.top,)).fetchall()
    outdir = ROOT / "data" / "research-subs"
    outdir.mkdir(parents=True, exist_ok=True)
    for r in rows:
        vid = r["video_id"]
        proc = run_ytdlp(["--skip-download", "--write-auto-subs", "--write-subs",
                          "--sub-langs", "en.*,sw.*", "--sub-format", "vtt",
                          "-o", str(outdir / "%(id)s.%(ext)s"),
                          f"https://www.youtube.com/watch?v={vid}"], timeout=120)
        subs = sorted(outdir.glob(f"{vid}.*.vtt")) or sorted(outdir.glob(f"{vid}.vtt"))
        if not subs:
            conn.execute("INSERT OR REPLACE INTO research_transcripts VALUES (?,?,?,?)",
                         (vid, now(), "none", ""))
            print(f"{vid}: no captions")
            continue
        raw = subs[0].read_text(errors="replace")
        text = vtt_to_text(raw)
        kind = "auto" if "auto" in subs[0].name or proc.stdout.count("automatic") else "creator"
        conn.execute("INSERT OR REPLACE INTO research_transcripts VALUES (?,?,?,?)",
                     (vid, now(), kind, text))
        for f in outdir.glob(f"{vid}.*"):
            f.unlink()
        print(f"{vid}: {kind} transcript, {len(text)} chars")
        time.sleep(args.delay)
    conn.commit()


def vtt_to_text(raw):
    lines, seen = [], set()
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith(("WEBVTT", "Kind:", "Language:")) or "-->" in line:
            continue
        clean = re.sub(r"<[^>]+>", "", line)
        if clean and clean not in seen:
            seen.add(clean)
            lines.append(clean)
    return " ".join(lines)


def report(args):
    conn = connect()
    rows = conn.execute(
        "SELECT s.composite, s.vsr, s.adv, s.chan_ratio, v.title, v.channel, v.view_count,"
        " v.channel_follower_count, v.upload_date, v.video_id, v.queries_json"
        " FROM research_scores s JOIN research_videos v ON v.video_id=s.video_id"
        " WHERE s.composite >= ? ORDER BY s.composite DESC", (args.min_score,)).fetchall()
    print(f"{'score':>5} {'views':>8} {'subs':>7} {'vsr':>6} {'title'}")
    for r in rows:
        vsr = f"{r['vsr']:.1f}" if r["vsr"] is not None else "-"
        subs = r["channel_follower_count"] or 0
        print(f"{r['composite']:>5.0f} {r['view_count'] or 0:>8} {subs:>7} {vsr:>6}  {(r['title'] or '')[:70]}")
    out = ROOT / "data" / "research" / "outlier-report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps([dict(r) for r in rows], indent=2))
    print(f"\nwrote {out} ({len(rows)} videos >= {args.min_score})")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("discover", "enrich", "score", "transcripts", "report"):
        p = sub.add_parser(name)
        p.add_argument("--delay", type=float, default=2.0)
        if name == "discover":
            p.add_argument("--max-per-query", type=int, default=25)
            p.add_argument("--queries-file", default=str(ROOT / "research-queries.json"))
        if name == "enrich":
            p.add_argument("--limit", type=int, default=60)
        if name == "transcripts":
            p.add_argument("--top", type=int, default=10)
        if name == "report":
            p.add_argument("--min-score", type=float, default=65)
    args = ap.parse_args()
    {"discover": discover, "enrich": enrich, "score": score,
     "transcripts": transcripts, "report": report}[args.cmd](args)


if __name__ == "__main__":
    main()
