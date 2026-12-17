"""Learning analyst: connect experiment outcomes to persistent production knowledge.

Promotion rules are intentionally conservative:
- no winners without minimum evidence enforced by experiments.evaluate();
- low-risk successful techniques may become automatic;
- medium/high-risk techniques become proven but still require human approval;
- negative or inconclusive outcomes remain documented so agents do not re-test them blindly.
"""
import argparse
import json
from datetime import date

import experiments
import intelligence_store
import learning_db


def technique_for_experiment(conn, experiment_id):
    row = conn.execute("SELECT * FROM technique_knowledge WHERE json_extract(constraints_json,'$.experiment_id')=?",
                       (experiment_id,)).fetchone()
    return dict(row) if row else None


def idea_for_experiment(conn, experiment_id):
    row = conn.execute("SELECT * FROM improvement_ideas WHERE experiment_id=?", (experiment_id,)).fetchone()
    return dict(row) if row else None


def review_experiments(db_path=None, adoption_threshold=0.05):
    conn = learning_db.connect(db_path)
    rows = [dict(r) for r in conn.execute("SELECT * FROM experiments WHERE decision IS NULL OR decision='in-progress'")]
    reviews = []
    for exp in rows:
        result = experiments.evaluate(conn, exp["experiment_id"], adoption_threshold=adoption_threshold)
        tech = technique_for_experiment(conn, exp["experiment_id"])
        idea = idea_for_experiment(conn, exp["experiment_id"])
        review = {"experiment_id": exp["experiment_id"], "decision": result.get("decision"),
                  "confidence": result.get("confidence"), "relative_lift": result.get("relative_lift")}
        if tech:
            constraints = json.loads(tech.get("constraints_json") or "{}")
            evidence = json.loads(tech.get("evidence_json") or "{}")
            evidence["experiment_result"] = result
            status = tech.get("status")
            auto_apply = False
            if result.get("decision") == "recommend-adoption-test" and result.get("confidence") in {"medium", "high"}:
                status = "proven"
                auto_apply = constraints.get("risk_level") == "low"
                review["knowledge_update"] = "promoted-to-proven" + ("-auto-low-risk" if auto_apply else "-requires-human-approval")
            elif result.get("decision") == "inconclusive-or-negative" and result.get("control", {}).get("n", 0) >= 2 and result.get("experimental", {}).get("n", 0) >= 2:
                status = "rejected" if (result.get("relative_lift") or 0) <= 0 else "candidate"
                review["knowledge_update"] = f"marked-{status}-after-controlled-test"
            else:
                review["knowledge_update"] = "kept-testing-insufficient-evidence"
            constraints["auto_apply"] = auto_apply
            constraints["requires_human_approval"] = not auto_apply
            intelligence_store.upsert_technique(conn, {
                "technique_id": tech["technique_id"], "title": tech["title"], "status": status,
                "guidance": tech["guidance"], "constraints": constraints, "evidence": evidence,
                "source_idea_id": tech.get("source_idea_id"),
            })
            if idea:
                new_idea_status = "proven" if status == "proven" else "rejected" if status == "rejected" else idea.get("status")
                conn.execute("UPDATE improvement_ideas SET status=?, updated_at=? WHERE idea_id=?",
                             (new_idea_status, intelligence_store.now(), idea["idea_id"]))
        reviews.append(review)
    conn.commit()
    summary = intelligence_store.export_state(conn)
    history_path = intelligence_store.INTEL_ROOT / "performance/improvement-history.md"
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a") as f:
        for r in reviews:
            f.write(f"\n## {date.today()} — {r['experiment_id']}\n\n")
            f.write(f"- Decision: `{r.get('decision')}`; confidence: `{r.get('confidence')}`; relative lift: `{r.get('relative_lift')}`\n")
            f.write(f"- Knowledge update: {r.get('knowledge_update', 'no technique linked')}\n")
    conn.close()
    return {"reviews": reviews, "export": summary}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--adoption-threshold", type=float, default=0.05)
    args = ap.parse_args()
    print(json.dumps(review_experiments(args.db, args.adoption_threshold), indent=2))


if __name__ == "__main__":
    main()
