"""Performance intelligence agent: convert stored evidence into cautious findings."""
import argparse
import json
from datetime import date
from pathlib import Path

import learning_db
import learning_report

ROOT = Path(__file__).resolve().parent.parent


def build_findings(report):
    findings = []
    if not any(learning_report.has_period_metrics(r) for r in report.get("snapshots", [])):
        findings.append({
            "type": "data-gap",
            "what_happened": "Videos are registered, but the Analytics API has not yet produced usable reporting-period rows.",
            "evidence": {
                "videos_tracked": report.get("videos_tracked"),
                "snapshot_count": len(report.get("snapshots", [])),
                "lifetime_views_by_video": {
                    r.get("video_id"): (r.get("metrics") or {}).get("lifetimeViews")
                    for r in report.get("snapshots", [])
                },
            },
            "relevant_video_ids": [v.get("video_id") for v in report.get("videos", [])],
            "possible_explanation": "The uploads are very new, low-view, or analytics are still inside YouTube's processing delay; the newest video is also private.",
            "confidence": "high",
            "recommended_experiment": "none-do-not-change-format-yet",
            "expected_impact": "establishes unbiased baselines before controlled experimentation",
            "risks": ["Changing format now would be untraceable guesswork"],
        })
    for comp in report.get("comparisons", []):
        for metric, m in comp.get("metrics", {}).items():
            if m.get("delta", 0) < 0:
                findings.append({
                    "type": "underperformance",
                    "what_happened": f"{comp.get('title') or comp['video_id']} is below the current channel benchmark for {metric}.",
                    "evidence": m,
                    "relevant_video_ids": [comp["video_id"]],
                    "possible_explanation": "unknown-correlation-only; inspect traffic mix and comparable production configuration",
                    "confidence": "low" if len(report.get("snapshots", [])) < 5 else "medium",
                    "recommended_experiment": "inspect-first-then-define-one-variable-test",
                    "expected_impact": "identify whether production or distribution explains the gap",
                    "risks": ["small sample", "traffic-source differences", "subject differences"],
                })
    for scene in report.get("retention_findings", [])[:5]:
        if scene.get("mean_relative_retention", 1) < 0.9:
            findings.append({
                "type": "scene-retention-weakness",
                "what_happened": f"Scene {scene['scene_id']} has below-average relative retention.",
                "evidence": scene,
                "relevant_video_ids": [scene["video_id"]],
                "possible_explanation": "drop-off, skipping, confusion, or replay behavior; inspect the actual scene before interpreting",
                "confidence": "low-until-cross-video-replication",
                "recommended_experiment": "scene-inspection-then-controlled-pacing-or-visual-test",
                "expected_impact": "reduce avoidable early exits without weakening teaching",
                "risks": ["retention spikes can indicate replay", "single-video evidence is unstable"],
            })
    return findings


def intelligence_context(db_path=None):
    conn = learning_db.connect(db_path)
    ideas = [dict(r) for r in conn.execute("""
      SELECT idea_id,title,status,integration_level,priority_score,proposed_adaptation,evidence_json
      FROM improvement_ideas ORDER BY priority_score DESC LIMIT 10
    """)]
    techniques = [dict(r) for r in conn.execute("""
      SELECT technique_id,title,status,guidance,constraints_json FROM technique_knowledge
      ORDER BY updated_at DESC LIMIT 10
    """)]
    conn.close()
    return {"ideas": ideas, "techniques": techniques}


def attach_relevant_adaptations(findings, context):
    by_keyword = []
    for idea in context.get("ideas", []):
        text = ((idea.get("title") or "") + " " + (idea.get("proposed_adaptation") or "")).lower()
        by_keyword.append((text, idea))
    for finding in findings:
        adaptations = []
        scene_type = ((finding.get("evidence") or {}).get("scene_type") or "")
        what = (finding.get("what_happened") or "").lower()
        for text, idea in by_keyword:
            if scene_type == "explanation" and any(k in text for k in ["visual", "explanation", "progressive"]):
                adaptations.append({"idea_id": idea["idea_id"], "title": idea["title"], "status": idea["status"],
                                    "proposed_adaptation": idea["proposed_adaptation"]})
            elif ("opening" in what or "early" in what or "first-30" in what) and any(k in text for k in ["question", "prediction", "hook"]):
                adaptations.append({"idea_id": idea["idea_id"], "title": idea["title"], "status": idea["status"],
                                    "proposed_adaptation": idea["proposed_adaptation"]})
        if adaptations:
            finding["competitive_intelligence_adaptations"] = adaptations[:3]
    return findings


def generate(db_path=None):
    report = learning_report.generate(db_path)
    findings = build_findings({**report, "snapshots": report.get("snapshot_rows", [])})
    context = intelligence_context(db_path)
    findings = attach_relevant_adaptations(findings, context)
    return {
        "generated_at": date.today().isoformat(),
        "findings": findings,
        "competitive_intelligence": {
            "top_ideas": [{k: i[k] for k in ["idea_id", "title", "status", "integration_level", "priority_score"]} for i in context["ideas"]],
            "techniques": [{k: t[k] for k in ["technique_id", "title", "status"]} for t in context["techniques"]],
        },
        "videos_tracked": report.get("videos_tracked"),
        "performance_snapshots": report.get("snapshots"),
        "active_experiments": report.get("active_experiments", []),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    args = ap.parse_args()
    out = generate(args.db)
    path = ROOT / f"data/analytics/performance-findings-{out['generated_at']}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    print("written:", path)


if __name__ == "__main__":
    main()
