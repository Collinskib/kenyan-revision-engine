"""Generate weekly learning reports, a simple dashboard, and the next-video scorecard."""
import argparse
import html
import json
from datetime import date
from pathlib import Path

import learning_db

ROOT = Path(__file__).resolve().parent.parent
CORE_KEYS = ["views", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage",
             "impressions", "impressionClickThroughRate", "likes", "comments", "shares",
             "subscribersGained", "subscribersLost"]


def latest_snapshots(conn):
    rows = conn.execute("""
      SELECT p.*, v.title, v.duration_s, v.grade, v.subject FROM performance_snapshots p
      LEFT JOIN videos v ON v.video_id=p.video_id
      WHERE p.id IN (SELECT MAX(id) FROM performance_snapshots GROUP BY video_id)
      ORDER BY p.period_end DESC
    """).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["metrics"] = json.loads(d.pop("metrics_json"))
        d["availability"] = json.loads(d.pop("availability_json") or "{}")
        result.append(d)
    return result


def numeric(v):
    return v if isinstance(v, (int, float)) else None


def has_period_metrics(row):
    # lifetime* values are Data API counters, not comparable reporting-period analytics.
    return any(not k.startswith("lifetime") and k not in {"traffic_sources"} and isinstance(v, (int, float))
               for k, v in row.get("metrics", {}).items())


def benchmarks(rows):
    out = {}
    for key in CORE_KEYS:
        vals = [numeric(r["metrics"].get(key)) for r in rows if has_period_metrics(r)]
        vals = [v for v in vals if v is not None]
        if vals:
            out[key] = sum(vals) / len(vals)
    return out


def compare_videos(rows, bench):
    comparisons = []
    if len(rows) < 2:
        return comparisons
    for r in rows:
        rel = {"video_id": r["video_id"], "title": r.get("title"), "metrics": {}}
        for key in ["averageViewPercentage", "averageViewDuration", "impressionClickThroughRate", "subscribersGained"]:
            val = numeric(r["metrics"].get(key))
            base = bench.get(key)
            if val is not None and base:
                rel["metrics"][key] = {"value": val, "benchmark": round(base, 3), "delta": round(val - base, 3)}
        if rel["metrics"]:
            comparisons.append(rel)
    return comparisons


def retention_findings(conn):
    rows = conn.execute("""
      SELECT video_id, scene_id, question_number, scene_type, elapsed_ratio, elapsed_s,
             audience_watch_ratio, relative_retention_performance
      FROM retention_segments ORDER BY video_id, elapsed_ratio
    """).fetchall()
    by_scene = {}
    for r in rows:
        key = (r["video_id"], r["scene_id"])
        cur = by_scene.setdefault(key, {"video_id": r["video_id"], "scene_id": r["scene_id"],
                                        "question_number": r["question_number"], "scene_type": r["scene_type"],
                                        "points": []})
        cur["points"].append(dict(r))
    findings = []
    for scene in by_scene.values():
        pts = scene.pop("points")
        if len(pts) < 2:
            continue
        first, last = pts[0], pts[-1]
        scene.update({
            "first_watch_ratio": first.get("audience_watch_ratio"),
            "last_watch_ratio": last.get("audience_watch_ratio"),
            "mean_relative_retention": round(sum((p.get("relative_retention_performance") or 1.0) for p in pts) / len(pts), 3),
            "sample_points": len(pts),
        })
        findings.append(scene)
    findings.sort(key=lambda x: x["mean_relative_retention"])
    return findings


def next_video_scorecard(rows, bench):
    quality = [
        "All answers independently verified",
        "Curriculum and examination relevance checked",
        "All diagrams and visual assets relevant",
        "Narration clear and paced",
        "Captions readable and accurately timed",
        "Human approval before publication",
    ]
    if not rows or not any(has_period_metrics(r) for r in rows):
        objectives = [
            {"priority": 1, "objective": "Establish a clean first-30-second retention baseline", "measurement": "scene-mapped audience retention at 24h/7d/28d"},
            {"priority": 2, "objective": "Establish thumbnail CTR and traffic-source baselines", "measurement": "impressions CTR; do not infer causality"},
            {"priority": 3, "objective": "Measure transition from MCQ speed round into structured questions", "measurement": "retention change around section-intro/question 31"},
        ]
        rationale = "No usable reporting-period performance metrics are stored yet; these are measurement objectives, not performance claims."
        return {"objectives": objectives, "quality_requirements": quality, "rationale": rationale}

    weakest = sorted((k for k in ["averageViewPercentage", "averageViewDuration", "impressionClickThroughRate"] if k in bench),
                     key=lambda k: bench[k])
    objectives = []
    labels = {
        "averageViewPercentage": "Improve the proportion of each revision video completed",
        "averageViewDuration": "Improve useful watch minutes without padding",
        "impressionClickThroughRate": "Improve honest thumbnail and title click appeal",
    }
    for i, key in enumerate(weakest[:3], 1):
        objectives.append({"priority": i, "objective": labels[key], "measurement": key})
    if not objectives:
        objectives.append({"priority": 1, "objective": "Fill missing analytics coverage before changing format", "measurement": "metric availability"})
    return {"objectives": objectives, "quality_requirements": quality,
            "rationale": "Priorities are derived from the weakest available channel benchmark metrics, not universal targets."}


def generate(db_path=None):
    conn = learning_db.connect(db_path)
    videos = [dict(r) for r in conn.execute("SELECT * FROM videos ORDER BY updated_at DESC")]
    production = [dict(r) for r in conn.execute("SELECT * FROM production_versions ORDER BY created_at DESC")]
    snaps = latest_snapshots(conn)
    bench = benchmarks(snaps)
    comps = compare_videos(snaps, bench)
    ret = retention_findings(conn)
    scorecard = next_video_scorecard(snaps, bench)
    report = {
        "generated_at": date.today().isoformat(),
        "videos_tracked": len(videos),
        "snapshots": len(snaps),
        "snapshot_rows": snaps,
        "benchmarks": {k: round(v, 3) for k, v in bench.items()},
        "comparisons": comps,
        "retention_findings": ret[:20],
        "scorecard": scorecard,
        "active_experiments": [dict(r) for r in conn.execute("SELECT * FROM experiments WHERE decision IS NULL OR decision='in-progress'")],
        "shorts": [dict(r) for r in conn.execute("SELECT content_id,format,subject,grade,status,youtube_id,created_at FROM shorts_content ORDER BY created_at DESC")],
        "intelligence": {
            "competitors": conn.execute("SELECT COUNT(*) FROM competitors").fetchone()[0],
            "competitor_videos": conn.execute("SELECT COUNT(*) FROM competitor_videos").fetchone()[0],
            "observations": conn.execute("SELECT COUNT(*) FROM competitor_observations").fetchone()[0],
            "ideas": [dict(r) for r in conn.execute("SELECT idea_id,title,status,integration_level,priority_score,confidence FROM improvement_ideas ORDER BY priority_score DESC LIMIT 10")],
            "techniques": [dict(r) for r in conn.execute("SELECT technique_id,title,status FROM technique_knowledge ORDER BY updated_at DESC LIMIT 10")],
        },
        "videos": videos,
        "production_versions": production,
    }
    conn.close()
    return report


def markdown(report):
    lines = [
        f"# Weekly learning report — {report['generated_at']}", "",
        f"Videos tracked: **{report['videos_tracked']}**; performance snapshots: **{report['snapshots']}**", "",
        "## Channel benchmarks", ""]
    if report["benchmarks"]:
        lines += [f"- `{k}`: {v}" for k, v in report["benchmarks"].items()]
    else:
        lines.append("No usable reporting-period metrics yet. Do not infer what worked; collect 24h/7d/28d analytics first.")
    lines += ["", "## Video comparisons", ""]
    if report["comparisons"]:
        for c in report["comparisons"]:
            lines.append(f"- `{c['video_id']}` {c.get('title') or ''}: " +
                         ", ".join(f"{k} delta {m['delta']:+.2f}" for k, m in c["metrics"].items()))
    else:
        lines.append("Not enough comparable snapshots for controlled comparison.")
    lines += ["", "## Scene/question retention findings", ""]
    if report["retention_findings"]:
        for f in report["retention_findings"][:10]:
            lines.append(f"- `{f['video_id']}` scene `{f['scene_id']}` Q{f.get('question_number')}: mean relative retention {f['mean_relative_retention']}")
    else:
        lines.append("No audience-retention curves ingested yet, so no scene-level findings have been generated.")
    lines += ["", "## Competitive intelligence", ""]
    intel = report.get("intelligence", {})
    lines.append(f"Tracked competitor channels: **{intel.get('competitors', 0)}**; analyzed videos: **{intel.get('competitor_videos', 0)}**; observations: **{intel.get('observations', 0)}**")
    if intel.get("ideas"):
        lines.append("")
        for idea in intel["ideas"][:5]:
            lines.append(f"- **{idea['title']}** — `{idea['status']}`, priority {idea.get('priority_score')}, confidence {idea.get('confidence')}")
    else:
        lines.append("No improvement ideas have been evaluated yet.")
    lines += ["", "## Active experiments", ""]
    if report["active_experiments"]:
        for e in report["active_experiments"]:
            lines.append(f"- `{e['experiment_id']}` ({e.get('variable')}): {e.get('hypothesis')} Primary metric: `{e.get('primary_metric')}`. Decision: {e.get('decision')}")
    else:
        lines.append("No active controlled experiments.")
    lines += ["", "## Next-video production scorecard", ""]
    for o in report["scorecard"]["objectives"]:
        lines.append(f"{o['priority']}. {o['objective']} — measured by `{o['measurement']}`")
    lines += ["", report["scorecard"]["rationale"], "", "## Quality requirements", ""]
    lines += [f"- {q}" for q in report["scorecard"]["quality_requirements"]]
    lines += ["", "## Guardrail", "",
              "These findings are correlations unless a controlled experiment isolates the production variable. Educational correctness and honest packaging outrank engagement metrics."]
    return "\n".join(lines) + "\n"


def dashboard_html(report):
    def esc(x): return html.escape(str(x if x is not None else ""))
    video_rows = "".join(f"<tr><td>{esc(v.get('video_id'))}</td><td>{esc(v.get('title'))}</td><td>{esc(v.get('duration_s'))}</td></tr>" for v in report["videos"])
    bench_rows = "".join(f"<tr><td><code>{esc(k)}</code></td><td>{esc(v)}</td></tr>" for k, v in report["benchmarks"].items()) or "<tr><td colspan=2>No snapshots yet</td></tr>"
    score_items = "".join(f"<li><b>{o['priority']}.</b> {esc(o['objective'])} <code>{esc(o['measurement'])}</code></li>" for o in report["scorecard"]["objectives"])
    intel = report.get("intelligence", {})
    idea_rows = "".join(
        f"<tr><td>{esc(i.get('title'))}</td><td><code>{esc(i.get('status'))}</code></td><td>{esc(i.get('integration_level'))}</td><td>{esc(i.get('priority_score'))}</td><td>{esc(i.get('confidence'))}</td></tr>"
        for i in intel.get("ideas", [])
    ) or "<tr><td colspan=5>No evaluated ideas yet</td></tr>"
    experiment_rows = "".join(
        f"<tr><td><code>{esc(e.get('experiment_id'))}</code></td><td>{esc(e.get('variable'))}</td><td>{esc(e.get('hypothesis'))}</td><td><code>{esc(e.get('primary_metric'))}</code></td><td>{esc(e.get('decision'))}</td></tr>"
        for e in report.get("active_experiments", [])
    ) or "<tr><td colspan=5>No active controlled experiments</td></tr>"
    technique_rows = "".join(
        f"<tr><td>{esc(t.get('title'))}</td><td><code>{esc(t.get('status'))}</code></td><td><code>{esc(t.get('technique_id'))}</code></td></tr>"
        for t in intel.get("techniques", [])
    ) or "<tr><td colspan=3>No techniques recorded yet</td></tr>"
    return f"""<!doctype html><meta charset=utf-8><title>Revision Engine Learning Dashboard</title>
<style>body{{font-family:system-ui;margin:32px;background:#101722;color:#eef4ff}}table{{border-collapse:collapse;margin:12px 0}}td,th{{border:1px solid #334;padding:7px 10px}}code{{color:#9fd3ff}}section{{margin-top:28px}}h1,h2{{color:#fff}}</style>
<h1>Revision Engine Learning Dashboard</h1><p>Generated {esc(report['generated_at'])} · {report['videos_tracked']} videos · {report['snapshots']} snapshots · {len(report.get('shorts', []))} Shorts</p>
<section><h2>Channel benchmarks</h2><table>{bench_rows}</table></section>
<section><h2>Tracked videos</h2><table><tr><th>ID</th><th>Title</th><th>Duration s</th></tr>{video_rows}</table></section>
<section><h2>Competitive intelligence</h2><p>{intel.get('competitors', 0)} channels · {intel.get('competitor_videos', 0)} videos · {intel.get('observations', 0)} observations · {len(intel.get('ideas', []))} ideas</p><table><tr><th>Idea</th><th>Status</th><th>Integration</th><th>Priority</th><th>Confidence</th></tr>{idea_rows}</table></section>
<section><h2>Technique lifecycle</h2><table><tr><th>Technique</th><th>Status</th><th>ID</th></tr>{technique_rows}</table><p><b>Rule:</b> only proven low-risk techniques marked auto-apply may become automatic production guidance.</p></section>
<section><h2>Active controlled experiments</h2><table><tr><th>ID</th><th>Variable</th><th>Hypothesis</th><th>Primary metric</th><th>Decision</th></tr>{experiment_rows}</table></section>
<section><h2>Next production scorecard</h2><ol>{score_items}</ol><p>{esc(report['scorecard']['rationale'])}</p></section>
<section><h2>Guardrail</h2><p>Correlation is not causation. Use controlled experiments; never weaken educational quality for retention.</p></section>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    args = ap.parse_args()
    report = generate(args.db)
    outdir = ROOT / "data/analytics"
    outdir.mkdir(exist_ok=True)
    stamp = report["generated_at"]
    (outdir / f"learning-report-{stamp}.json").write_text(json.dumps(report, indent=2))
    (outdir / f"learning-report-{stamp}.md").write_text(markdown(report))
    (outdir / "dashboard.html").write_text(dashboard_html(report))
    print(markdown(report))
    print("written:", outdir / f"learning-report-{stamp}.md")
    print("dashboard:", outdir / "dashboard.html")


if __name__ == "__main__":
    main()
