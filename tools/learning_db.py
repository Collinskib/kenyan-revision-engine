"""Permanent learning database for the closed-loop production system."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "learning.sqlite"


def connect(path=None):
    db = Path(path) if path else DB_PATH
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    init(conn)
    return conn


def init(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS videos (
      video_id TEXT PRIMARY KEY,
      production_key TEXT,
      title TEXT,
      description TEXT,
      subject TEXT,
      grade TEXT,
      topic TEXT,
      duration_s REAL,
      published_at TEXT,
      video_type TEXT,
      thumbnail_path TEXT,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS production_versions (
      video_id TEXT PRIMARY KEY,
      production_key TEXT,
      script_version TEXT,
      template_version TEXT,
      hook_style TEXT,
      question_presentation_style TEXT,
      countdown_duration REAL,
      answer_reveal_style TEXT,
      explanation_style TEXT,
      narration_version TEXT,
      editing_version TEXT,
      thumbnail_version TEXT,
      agent_versions_json TEXT,
      config_json TEXT,
      created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS scenes (
      video_id TEXT NOT NULL,
      scene_id TEXT NOT NULL,
      start_s REAL NOT NULL,
      end_s REAL NOT NULL,
      question_number INTEGER,
      scene_type TEXT,
      visual_kind TEXT,
      production_json TEXT,
      PRIMARY KEY (video_id, scene_id)
    );
    CREATE TABLE IF NOT EXISTS performance_snapshots (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      video_id TEXT NOT NULL,
      snapshot_date TEXT NOT NULL,
      period_start TEXT NOT NULL,
      period_end TEXT NOT NULL,
      retrieved_at TEXT NOT NULL,
      metrics_json TEXT NOT NULL,
      availability_json TEXT,
      UNIQUE(video_id, snapshot_date, period_start, period_end)
    );
    CREATE TABLE IF NOT EXISTS retention_segments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      video_id TEXT NOT NULL,
      snapshot_date TEXT NOT NULL,
      elapsed_ratio REAL NOT NULL,
      elapsed_s REAL,
      scene_id TEXT,
      question_number INTEGER,
      scene_type TEXT,
      audience_watch_ratio REAL,
      relative_retention_performance REAL,
      started_watching REAL,
      stopped_watching REAL,
      UNIQUE(video_id, snapshot_date, elapsed_ratio)
    );
    CREATE TABLE IF NOT EXISTS experiments (
      experiment_id TEXT PRIMARY KEY,
      hypothesis TEXT NOT NULL,
      variable TEXT,
      control_config_json TEXT,
      experimental_config_json TEXT,
      videos_json TEXT,
      start_date TEXT,
      end_date TEXT,
      primary_metric TEXT,
      secondary_metrics_json TEXT,
      results_json TEXT,
      confidence TEXT,
      decision TEXT,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS lessons (
      lesson_id TEXT PRIMARY KEY,
      finding TEXT NOT NULL,
      supporting_videos_json TEXT,
      evidence_json TEXT,
      confidence TEXT,
      applicable_subjects_json TEXT,
      recommended_change TEXT,
      adopted INTEGER DEFAULT 0,
      validated INTEGER DEFAULT 0,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS agent_versions (
      agent_name TEXT NOT NULL,
      version TEXT NOT NULL,
      prompt_or_config_json TEXT,
      changes TEXT,
      date_introduced TEXT,
      reason TEXT,
      results_json TEXT,
      PRIMARY KEY (agent_name, version)
    );

    CREATE TABLE IF NOT EXISTS competitors (
      channel_id TEXT PRIMARY KEY,
      channel_title TEXT,
      category TEXT,
      url TEXT,
      subscriber_count INTEGER,
      video_count INTEGER,
      active INTEGER DEFAULT 1,
      notes TEXT,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS competitor_videos (
      video_id TEXT PRIMARY KEY,
      channel_id TEXT,
      channel_title TEXT,
      title TEXT,
      description TEXT,
      published_at TEXT,
      duration_s REAL,
      view_count INTEGER,
      like_count INTEGER,
      comment_count INTEGER,
      tags_json TEXT,
      metrics_json TEXT,
      analysis_json TEXT,
      outperform_score REAL,
      fetched_at TEXT
    );
    CREATE TABLE IF NOT EXISTS competitor_observations (
      observation_id TEXT PRIMARY KEY,
      channel_id TEXT,
      video_id TEXT,
      observation_type TEXT,
      observation TEXT,
      evidence_json TEXT,
      confidence TEXT,
      created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS improvement_ideas (
      idea_id TEXT PRIMARY KEY,
      title TEXT,
      observation TEXT,
      proposed_adaptation TEXT,
      integration_points_json TEXT,
      expected_benefit TEXT,
      evidence_json TEXT,
      status TEXT,
      confidence TEXT,
      risk_level TEXT,
      feasibility_score REAL,
      impact_score REAL,
      priority_score REAL,
      source TEXT,
      integration_level TEXT,
      experiment_id TEXT,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS technique_knowledge (
      technique_id TEXT PRIMARY KEY,
      title TEXT,
      status TEXT,
      guidance TEXT,
      constraints_json TEXT,
      evidence_json TEXT,
      source_idea_id TEXT,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS shorts_content (
      content_id TEXT PRIMARY KEY,
      question_id TEXT,
      format TEXT,
      subject TEXT,
      grade TEXT,
      topic TEXT,
      related_longform TEXT,
      production_version TEXT,
      script_hash TEXT,
      video_path TEXT,
      youtube_id TEXT,
      status TEXT,
      created_at TEXT,
      updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS shorts_relationships (
      content_id TEXT NOT NULL,
      relationship_type TEXT NOT NULL,
      target_id TEXT NOT NULL,
      metadata_json TEXT,
      PRIMARY KEY (content_id, relationship_type, target_id)
    );
    CREATE TABLE IF NOT EXISTS quality_checks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      video_id TEXT NOT NULL,
      check_date TEXT NOT NULL,
      checker TEXT,
      passed INTEGER,
      report_json TEXT,
      UNIQUE(video_id, check_date, checker)
    );
    """)
    # Lightweight migrations for databases created before later columns existed.
    existing = {r[1] for r in conn.execute("PRAGMA table_info(retention_segments)")}
    for name, ddl in {"started_watching": "REAL", "stopped_watching": "REAL"}.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE retention_segments ADD COLUMN {name} {ddl}")
    ideas_existing = {r[1] for r in conn.execute("PRAGMA table_info(improvement_ideas)")}
    if ideas_existing and "integration_level" not in ideas_existing:
        conn.execute("ALTER TABLE improvement_ideas ADD COLUMN integration_level TEXT")
    # Format-metadata columns for the CBC-hub feedback engine (2026-12-19): associate
    # performance with video format/pillar/audience so formats can be compared.
    videos_existing = {r[1] for r in conn.execute("PRAGMA table_info(videos)")}
    for name, ddl in {"video_format": "TEXT", "pillar": "TEXT", "audience": "TEXT", "topic_key": "TEXT"}.items():
        if name not in videos_existing:
            conn.execute(f"ALTER TABLE videos ADD COLUMN {name} {ddl}")
    conn.commit()


def now():
    return datetime.now().isoformat(timespec="seconds")


def upsert_video(conn, row):
    ts = now()
    row = dict(row)
    row.setdefault("created_at", ts)
    row["updated_at"] = ts
    cols = ["video_id", "production_key", "title", "description", "subject", "grade", "topic",
            "duration_s", "published_at", "video_type", "thumbnail_path", "created_at", "updated_at",
            "video_format", "pillar", "audience", "topic_key"]
    values = [row.get(c) for c in cols]
    conn.execute("""
      INSERT INTO videos (video_id,production_key,title,description,subject,grade,topic,duration_s,published_at,video_type,thumbnail_path,created_at,updated_at,video_format,pillar,audience,topic_key)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(video_id) DO UPDATE SET
        production_key=COALESCE(excluded.production_key,videos.production_key),
        title=COALESCE(excluded.title,videos.title),
        description=COALESCE(excluded.description,videos.description),
        subject=COALESCE(excluded.subject,videos.subject),
        grade=COALESCE(excluded.grade,videos.grade),
        topic=COALESCE(excluded.topic,videos.topic),
        duration_s=COALESCE(excluded.duration_s,videos.duration_s),
        published_at=COALESCE(excluded.published_at,videos.published_at),
        video_type=COALESCE(excluded.video_type,videos.video_type),
        thumbnail_path=COALESCE(excluded.thumbnail_path,videos.thumbnail_path),
        video_format=COALESCE(excluded.video_format,videos.video_format),
        pillar=COALESCE(excluded.pillar,videos.pillar),
        audience=COALESCE(excluded.audience,videos.audience),
        topic_key=COALESCE(excluded.topic_key,videos.topic_key),
        updated_at=excluded.updated_at
    """, values)


def upsert_production_version(conn, row):
    row = dict(row)
    row.setdefault("created_at", now())
    cols = ["video_id", "production_key", "script_version", "template_version", "hook_style",
            "question_presentation_style", "countdown_duration", "answer_reveal_style", "explanation_style",
            "narration_version", "editing_version", "thumbnail_version", "agent_versions_json", "config_json", "created_at"]
    conn.execute("""
      INSERT OR REPLACE INTO production_versions
      (video_id,production_key,script_version,template_version,hook_style,question_presentation_style,countdown_duration,
       answer_reveal_style,explanation_style,narration_version,editing_version,thumbnail_version,agent_versions_json,config_json,created_at)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, [row.get(c) for c in cols])


def replace_scenes(conn, video_id, scenes):
    conn.execute("DELETE FROM scenes WHERE video_id=?", (video_id,))
    for s in scenes:
        conn.execute("""
          INSERT OR REPLACE INTO scenes (video_id,scene_id,start_s,end_s,question_number,scene_type,visual_kind,production_json)
          VALUES (?,?,?,?,?,?,?,?)
        """, (video_id, s["scene_id"], s["start_s"], s["end_s"], s.get("question_number"),
              s.get("scene_type"), s.get("visual_kind"), json.dumps(s, sort_keys=True)))


def upsert_snapshot(conn, video_id, snapshot_date, period_start, period_end, metrics, availability=None):
    conn.execute("""
      INSERT OR REPLACE INTO performance_snapshots
      (video_id,snapshot_date,period_start,period_end,retrieved_at,metrics_json,availability_json)
      VALUES (?,?,?,?,?,?,?)
    """, (video_id, snapshot_date, period_start, period_end, now(), json.dumps(metrics, sort_keys=True),
          json.dumps(availability or {}, sort_keys=True)))


def upsert_short(conn, row):
    ts = now()
    row = dict(row)
    row.setdefault("created_at", ts)
    row["updated_at"] = ts
    cols = ["content_id", "question_id", "format", "subject", "grade", "topic", "related_longform",
            "production_version", "script_hash", "video_path", "youtube_id", "status", "created_at", "updated_at"]
    conn.execute("""
      INSERT OR REPLACE INTO shorts_content
      (content_id,question_id,format,subject,grade,topic,related_longform,production_version,script_hash,video_path,youtube_id,status,created_at,updated_at)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, [row.get(c) for c in cols])


def link_short(conn, content_id, relationship_type, target_id, metadata=None):
    conn.execute("""
      INSERT OR REPLACE INTO shorts_relationships (content_id,relationship_type,target_id,metadata_json)
      VALUES (?,?,?,?)
    """, (content_id, relationship_type, target_id, json.dumps(metadata or {}, sort_keys=True)))


def scene_at(conn, video_id, elapsed_s):
    row = conn.execute("""
      SELECT * FROM scenes WHERE video_id=? AND start_s<=? AND end_s>? ORDER BY start_s LIMIT 1
    """, (video_id, elapsed_s, elapsed_s)).fetchone()
    if row is None:
        row = conn.execute("SELECT * FROM scenes WHERE video_id=? ORDER BY start_s DESC LIMIT 1", (video_id,)).fetchone()
    return dict(row) if row else None


def upsert_retention_point(conn, video_id, snapshot_date, elapsed_ratio, elapsed_s, watch_ratio, relative_perf, started=None, stopped=None):
    scene = scene_at(conn, video_id, elapsed_s) if elapsed_s is not None else None
    conn.execute("""
      INSERT OR REPLACE INTO retention_segments
      (video_id,snapshot_date,elapsed_ratio,elapsed_s,scene_id,question_number,scene_type,audience_watch_ratio,relative_retention_performance,started_watching,stopped_watching)
      VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, (video_id, snapshot_date, elapsed_ratio, elapsed_s,
          scene.get("scene_id") if scene else None,
          scene.get("question_number") if scene else None,
          scene.get("scene_type") if scene else None,
          watch_ratio, relative_perf, started, stopped))
