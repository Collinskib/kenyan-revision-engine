"""Persistence helpers for the competitive-intelligence learning layer."""
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTEL_ROOT = ROOT / "data" / "youtube-intelligence"


def now():
    return datetime.now().isoformat(timespec="seconds")


def ensure_dirs():
    for sub in ["competitors/channel-observations", "competitors/video-analysis", "discoveries/opportunity-reports",
                "experiments", "knowledge", "performance", "reports"]:
        (INTEL_ROOT / sub).mkdir(parents=True, exist_ok=True)
    return INTEL_ROOT


def slugify(text, max_len=60):
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return (slug or "untitled")[:max_len].strip("-")


def dump_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True))


def upsert_competitor(conn, row):
    ts = now()
    row = dict(row)
    row.setdefault("created_at", ts)
    row["updated_at"] = ts
    conn.execute("""
      INSERT INTO competitors (channel_id,channel_title,category,url,subscriber_count,video_count,active,notes,created_at,updated_at)
      VALUES (?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(channel_id) DO UPDATE SET
        channel_title=COALESCE(excluded.channel_title,competitors.channel_title),
        category=COALESCE(excluded.category,competitors.category),
        url=COALESCE(excluded.url,competitors.url),
        subscriber_count=COALESCE(excluded.subscriber_count,competitors.subscriber_count),
        video_count=COALESCE(excluded.video_count,competitors.video_count),
        active=CASE WHEN excluded.active=1 THEN 1 ELSE competitors.active END,
        notes=COALESCE(excluded.notes,competitors.notes),
        updated_at=excluded.updated_at
    """, (row.get("channel_id"), row.get("channel_title"), row.get("category"), row.get("url"),
          row.get("subscriber_count"), row.get("video_count"), row.get("active", 1), row.get("notes"),
          row.get("created_at"), row.get("updated_at")))


def upsert_competitor_video(conn, row):
    analysis = dict(row.get("analysis") or {})
    existing = conn.execute("SELECT analysis_json FROM competitor_videos WHERE video_id=?", (row.get("video_id"),)).fetchone()
    if existing and existing["analysis_json"]:
        try:
            prior_analysis = json.loads(existing["analysis_json"])
            merged = dict(prior_analysis)
            merged.update(analysis)
            analysis = merged
        except Exception:
            pass
    conn.execute("""
      INSERT OR REPLACE INTO competitor_videos
      (video_id,channel_id,channel_title,title,description,published_at,duration_s,view_count,like_count,comment_count,tags_json,metrics_json,analysis_json,outperform_score,fetched_at)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (row.get("video_id"), row.get("channel_id"), row.get("channel_title"), row.get("title"),
          row.get("description"), row.get("published_at"), row.get("duration_s"), row.get("view_count"),
          row.get("like_count"), row.get("comment_count"), json.dumps(row.get("tags") or [], sort_keys=True),
          json.dumps(row.get("metrics") or {}, sort_keys=True), json.dumps(analysis, sort_keys=True),
          row.get("outperform_score"), row.get("fetched_at") or now()))


def add_observation(conn, observation_id, channel_id, video_id, observation_type, observation, evidence, confidence):
    conn.execute("""
      INSERT OR REPLACE INTO competitor_observations
      (observation_id,channel_id,video_id,observation_type,observation,evidence_json,confidence,created_at)
      VALUES (?,?,?,?,?,?,?,?)
    """, (observation_id, channel_id, video_id, observation_type, observation,
          json.dumps(evidence or {}, sort_keys=True), confidence, now()))


def upsert_idea(conn, row):
    ts = now()
    row = dict(row)
    row.setdefault("created_at", ts)
    row["updated_at"] = ts
    conn.execute("""
      INSERT INTO improvement_ideas
      (idea_id,title,observation,proposed_adaptation,integration_points_json,expected_benefit,evidence_json,status,confidence,risk_level,feasibility_score,impact_score,priority_score,source,integration_level,experiment_id,created_at,updated_at)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(idea_id) DO UPDATE SET
        title=excluded.title,
        observation=excluded.observation,
        proposed_adaptation=excluded.proposed_adaptation,
        integration_points_json=excluded.integration_points_json,
        expected_benefit=excluded.expected_benefit,
        evidence_json=excluded.evidence_json,
        status=excluded.status,
        confidence=excluded.confidence,
        risk_level=excluded.risk_level,
        feasibility_score=excluded.feasibility_score,
        impact_score=excluded.impact_score,
        priority_score=excluded.priority_score,
        source=excluded.source,
        integration_level=excluded.integration_level,
        experiment_id=COALESCE(excluded.experiment_id,improvement_ideas.experiment_id),
        updated_at=excluded.updated_at
    """, (row.get("idea_id"), row.get("title"), row.get("observation"), row.get("proposed_adaptation"),
          json.dumps(row.get("integration_points") or [], sort_keys=True), row.get("expected_benefit"),
          json.dumps(row.get("evidence") or {}, sort_keys=True), row.get("status", "discovered"),
          row.get("confidence", "medium"), row.get("risk_level", "medium"), row.get("feasibility_score"),
          row.get("impact_score"), row.get("priority_score"), row.get("source", "competitive-intelligence"),
          row.get("integration_level", "experimental"), row.get("experiment_id"), row.get("created_at"), row.get("updated_at")))


def upsert_technique(conn, row):
    ts = now()
    row = dict(row)
    row.setdefault("created_at", ts)
    row["updated_at"] = ts
    conn.execute("""
      INSERT INTO technique_knowledge
      (technique_id,title,status,guidance,constraints_json,evidence_json,source_idea_id,created_at,updated_at)
      VALUES (?,?,?,?,?,?,?,?,?)
      ON CONFLICT(technique_id) DO UPDATE SET
        title=excluded.title,
        status=excluded.status,
        guidance=excluded.guidance,
        constraints_json=excluded.constraints_json,
        evidence_json=excluded.evidence_json,
        source_idea_id=excluded.source_idea_id,
        updated_at=excluded.updated_at
    """, (row.get("technique_id"), row.get("title"), row.get("status"), row.get("guidance"),
          json.dumps(row.get("constraints") or {}, sort_keys=True), json.dumps(row.get("evidence") or {}, sort_keys=True),
          row.get("source_idea_id"), row.get("created_at"), row.get("updated_at")))


def rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def idea_from_row(row):
    d = dict(row)
    for key, target, default in [
        ("integration_points_json", "integration_points", []),
        ("evidence_json", "evidence", {}),
    ]:
        if key in d:
            d[target] = json.loads(d.pop(key) or json.dumps(default))
    return d


def export_state(conn):
    """Mirror the intelligence database into transparent files for agents/humans."""
    ensure_dirs()
    competitors = rows(conn, "SELECT * FROM competitors ORDER BY category,channel_title")
    videos = rows(conn, "SELECT * FROM competitor_videos ORDER BY fetched_at DESC")
    observations = rows(conn, "SELECT * FROM competitor_observations ORDER BY created_at DESC")
    ideas = rows(conn, "SELECT * FROM improvement_ideas ORDER BY priority_score DESC,created_at DESC")
    techniques = rows(conn, "SELECT * FROM technique_knowledge ORDER BY updated_at DESC")
    experiments = rows(conn, "SELECT * FROM experiments ORDER BY updated_at DESC")

    dump_json(INTEL_ROOT / "competitors/competitor-database.json", {"generated_at": now(), "channels": competitors})
    dump_json(INTEL_ROOT / "discoveries/discovered-ideas.json", {"generated_at": now(), "ideas": ideas})
    dump_json(INTEL_ROOT / "experiments/experiment-backlog.json", {
        "generated_at": now(),
        "ideas": [i for i in ideas if i.get("status") in {"discovered", "evaluated", "awaiting-experiment"}],
    })
    dump_json(INTEL_ROOT / "experiments/active-experiments.json", {
        "generated_at": now(),
        "experiments": [e for e in experiments if e.get("decision") in (None, "in-progress")],
    })
    dump_json(INTEL_ROOT / "experiments/completed-experiments.json", {
        "generated_at": now(),
        "experiments": [e for e in experiments if e.get("decision") not in (None, "in-progress")],
    })
    dump_json(INTEL_ROOT / "knowledge/production-guidance.json", production_guidance(conn))

    write_knowledge_markdown(techniques, ideas, observations)
    return {"competitors": len(competitors), "videos": len(videos), "observations": len(observations),
            "ideas": len(ideas), "techniques": len(techniques)}


def production_guidance(conn):
    """Machine-readable guidance future productions may safely apply.

    Only proven low-risk techniques are automatic. Experimental techniques are
    included as candidates with explicit constraints; strategic/high-risk ideas
    require human approval and are never automatic.
    """
    techniques = rows(conn, "SELECT * FROM technique_knowledge ORDER BY updated_at DESC")
    automatic, candidates, prohibited = [], [], []
    for t in techniques:
        constraints = json.loads(t.get("constraints_json") or "{}")
        item = {"technique_id": t["technique_id"], "title": t["title"], "guidance": t["guidance"],
                "constraints": constraints, "status": t["status"]}
        if t["status"] == "proven" and constraints.get("risk_level") == "low" and constraints.get("auto_apply", False):
            automatic.append(item)
        elif t["status"] in {"testing", "candidate"}:
            candidates.append(item)
        elif t["status"] in {"rejected", "failed"}:
            prohibited.append(item)
    ideas = rows(conn, "SELECT * FROM improvement_ideas WHERE status IN ('evaluated','awaiting-experiment') ORDER BY priority_score DESC LIMIT 10")
    return {"generated_at": now(), "automatic_low_risk": automatic, "experimental_candidates": candidates,
            "requires_human_approval": [i for i in ideas if i.get("integration_level") == "strategic"],
            "do_not_repeat": prohibited}


def write_knowledge_markdown(techniques, ideas, observations):
    ensure_dirs()
    by_status = {}
    for t in techniques:
        by_status.setdefault(t.get("status") or "candidate", []).append(t)

    def technique_lines(status):
        lines = []
        for t in by_status.get(status, []):
            constraints = json.loads(t.get("constraints_json") or "{}")
            lines.append(f"## {t['title']}\n\n- ID: `{t['technique_id']}`\n- Guidance: {t.get('guidance')}\n- Risk: {constraints.get('risk_level', 'unknown')}\n- Evidence: `{t.get('source_idea_id') or 'direct'}`\n")
        return lines

    proven = ["# Proven techniques\n", "These techniques have supporting evidence. Low-risk items may be automatically applied only when listed in production-guidance.json.\n"] + technique_lines("proven")
    failed = ["# Failed or rejected techniques\n", "Do not re-test these without new evidence.\n"] + technique_lines("rejected") + technique_lines("failed")
    audience = ["# Audience insights\n", "Competitor-comment and own-analytics insights collected by the intelligence layer.\n"]
    for o in observations[:100]:
        if (o.get("observation_type") or "").startswith("audience"):
            audience.append(f"- `{o.get('video_id')}` {o.get('observation')} (confidence: {o.get('confidence')})\n")
    practices = ["# Production best practices\n", "Current evaluated opportunities. They are not permanent rules until validated.\n"]
    for i in ideas[:100]:
        if i.get("status") in {"evidence-stale", "rejected", "failed"}:
            continue
        practices.append(f"## {i.get('title')}\n\n- Status: `{i.get('status')}`; integration: `{i.get('integration_level')}`; priority: {i.get('priority_score')}\n- Observation: {i.get('observation')}\n- Adaptation: {i.get('proposed_adaptation')}\n- Expected benefit: {i.get('expected_benefit')}\n")
    (INTEL_ROOT / "knowledge/proven-techniques.md").write_text("\n".join(proven))
    (INTEL_ROOT / "knowledge/failed-techniques.md").write_text("\n".join(failed))
    (INTEL_ROOT / "knowledge/audience-insights.md").write_text("\n".join(audience))
    (INTEL_ROOT / "knowledge/production-best-practices.md").write_text("\n".join(practices))
