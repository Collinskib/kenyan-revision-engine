"""Generate the pre-production intelligence brief agents must follow.

This is the integration point between competitive intelligence, controlled
experiments, defect memory and actual production. It does not randomly apply
competitor techniques. It selects at most one active experimental variable for
the next comparable production and separates automatic proven low-risk guidance
from strategic ideas requiring human approval.
"""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import intelligence_store
import learning_db
import learning_report
from lessons import load as load_lessons

ROOT = Path(__file__).resolve().parent.parent
BRIEF_ROOT = ROOT / "data" / "production-briefs"


def load_json_field(row, key, default):
    try:
        return json.loads(row.get(key) or json.dumps(default))
    except Exception:
        return default


def relevant_to_type(idea, video_type):
    text = " ".join([
        idea.get("title") or "", idea.get("proposed_adaptation") or "",
        idea.get("integration_points_json") or "",
    ]).lower()
    shorts_specific = bool(re.search(r"\bshorts\b|\bshort-form\b|\bshortform\b|\bfeed\b|\bvertical\b", text))
    longform_specific = bool(re.search(r"\blong-form\b|\blongform\b|\bchapter|\bcomplete-paper\b", text))
    if video_type == "short":
        return not longform_specific
    return not shorts_specific


def choose_experiment(ideas, video_type):
    testing = [i for i in ideas if i.get("status") == "testing" and relevant_to_type(i, video_type)]
    testing.sort(key=lambda i: i.get("priority_score") or 0, reverse=True)
    return testing[0] if testing else None


def generate(video_type="longform", production_key=None, db_path=None):
    conn = learning_db.connect(db_path)
    intelligence_store.export_state(conn)
    guidance = intelligence_store.production_guidance(conn)
    ideas = [dict(r) for r in conn.execute("SELECT * FROM improvement_ideas ORDER BY priority_score DESC")]
    report = learning_report.generate(db_path)
    selected = choose_experiment(ideas, video_type)
    experiment_conflicts = []
    if selected and selected.get("experiment_id"):
        sel_evidence = load_json_field(selected, "evidence_json", {})
        sel_var = ((sel_evidence.get("experiment_design") or {}).get("variable"))
        if sel_var:
            for exp in conn.execute("SELECT experiment_id,hypothesis,decision FROM experiments WHERE variable=? AND experiment_id<>? AND (decision IS NULL OR decision='in-progress')",
                                    (sel_var, selected["experiment_id"])).fetchall():
                experiment_conflicts.append(dict(exp))
    awaiting = [i for i in ideas if i.get("status") in {"awaiting-experiment", "evaluated"} and relevant_to_type(i, video_type)]
    immediate = [i for i in ideas if i.get("status") == "approved-immediate" and relevant_to_type(i, video_type)]
    strategic = [i for i in ideas if i.get("integration_level") == "strategic" and relevant_to_type(i, video_type)]
    lessons = load_lessons()
    conn.close()

    measurement_objectives = report.get("scorecard", {}).get("objectives", [])
    if video_type == "short":
        measurement_objectives = [
            {"priority": 1, "objective": "Establish Shorts feed baseline: shown in feed and viewed-versus-swiped-away", "measurement": "YouTube Studio export; query API marks these unavailable"},
            {"priority": 2, "objective": "Compare completion and engaged views by Short format, subject and duration", "measurement": "averageViewPercentage; engagedViews; format cohorts"},
            {"priority": 3, "objective": "Measure whether Shorts create useful long-form revision pathways", "measurement": "subscribersGained; comments; relationship metadata; traffic where available"},
        ]

    controlled_production_config = {}
    if selected:
        evidence = load_json_field(selected, "evidence_json", {})
        design = evidence.get("experiment_design") or {}
        variable = design.get("variable")
        experimental = design.get("experimental")
        if variable and isinstance(experimental, dict) and experimental:
            # Copy the exact experimental variable value into production_config.
            # This makes experiment assignment deterministic instead of relying on
            # fuzzy matching of human-readable style names.
            controlled_production_config[variable] = next(iter(experimental.values()))

    brief = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "production_key": production_key,
        "video_type": video_type,
        "educational_non_negotiables": [
            "Never invent or weaken correct answers.",
            "Recreate questions rather than reproducing source papers verbatim.",
            "Human approval is required before publication.",
            "Engagement optimization must not reduce teaching clarity or honest packaging.",
        ],
        "automatic_proven_low_risk": guidance.get("automatic_low_risk", []),
        "selected_controlled_experiment": selected,
        "controlled_experiment_production_config": controlled_production_config,
        "experiment_conflicts": experiment_conflicts,
        "approved_immediate_script_guidance": immediate[:5],
        "experimental_candidates_not_yet_proven": awaiting[:5],
        "strategic_ideas_requiring_human_approval": strategic[:5],
        "do_not_repeat": guidance.get("do_not_repeat", []),
        "measurement_objectives": measurement_objectives,
        "quality_requirements": report.get("scorecard", {}).get("quality_requirements", []),
        "defect_memory_count": len(lessons),
        "defect_memory": lessons,
        "one_variable_rule": "Apply at most one active experimental production variable per comparable video; do not stack multiple unproven changes.",
    }
    return brief


def markdown(brief):
    lines = [f"# Production intelligence brief — {brief['generated_at']}", "",
             f"Video type: `{brief['video_type']}`" + (f"; production: `{brief['production_key']}`" if brief.get("production_key") else ""), "",
             "## Non-negotiable educational constraints", ""]
    lines += [f"- {x}" for x in brief["educational_non_negotiables"]]
    lines += ["", "## Automatic proven low-risk guidance", ""]
    if brief["automatic_proven_low_risk"]:
        for t in brief["automatic_proven_low_risk"]:
            lines.append(f"- **{t['title']}**: {t['guidance']}")
    else:
        lines.append("No competitor-derived technique has enough evidence for automatic application yet.")
    lines += ["", "## Controlled experiment for this production", ""]
    sel = brief.get("selected_controlled_experiment")
    if sel:
        evidence = json.loads(sel.get("evidence_json") or "{}")
        design = evidence.get("experiment_design") or {}
        lines += [
            f"- Idea: **{sel['title']}** (`{sel['idea_id']}`)",
            f"- Variable: `{design.get('variable')}`; primary metric: `{design.get('primary_metric')}`",
            f"- Adaptation: {sel['proposed_adaptation']}",
            f"- Copy this exact experiment value into `production_config`: `{json.dumps(brief.get('controlled_experiment_production_config') or {}, sort_keys=True)}`",
            "- Apply only this one experimental variable; keep the rest of the production configuration comparable.",
        ]
    else:
        lines.append("No active experiment matches this video type. Do not invent a format change just to test something.")
    if brief.get("experiment_conflicts"):
        lines += ["", "## Experiment overlap warning", ""]
        lines.append("Other active experiments use the same production variable. Do not interpret results causally until assignments are clearly separated:")
        for exp in brief["experiment_conflicts"]:
            lines.append(f"- `{exp['experiment_id']}`: {exp.get('hypothesis')}")
    lines += ["", "## Approved immediate low-risk script guidance", ""]
    if brief.get("approved_immediate_script_guidance"):
        lines.append("These may guide individual scripts because they are low-risk educational improvements, but they are not permanent production rules until measured:")
        for idea in brief["approved_immediate_script_guidance"]:
            lines.append(f"- **{idea['title']}**: {idea.get('proposed_adaptation')}")
    else:
        lines.append("None.")
    lines += ["", "## Candidates awaiting evidence", ""]
    for idea in brief["experimental_candidates_not_yet_proven"][:5]:
        lines.append(f"- **{idea['title']}** — priority {idea.get('priority_score')}; status `{idea.get('status')}`. Not a permanent rule.")
    if not brief["experimental_candidates_not_yet_proven"]:
        lines.append("None.")
    lines += ["", "## Strategic ideas requiring human approval", ""]
    for idea in brief["strategic_ideas_requiring_human_approval"][:5]:
        lines.append(f"- **{idea['title']}** — {idea.get('proposed_adaptation')}")
    if not brief["strategic_ideas_requiring_human_approval"]:
        lines.append("None.")
    lines += ["", "## Do not repeat", ""]
    for t in brief["do_not_repeat"]:
        lines.append(f"- **{t['title']}**: {t.get('guidance')}")
    if not brief["do_not_repeat"]:
        lines.append("No failed/rejected techniques recorded yet.")
    lines += ["", "## Measurement objectives", ""]
    for o in brief["measurement_objectives"]:
        lines.append(f"- {o.get('objective')} — measured by `{o.get('measurement')}`")
    lines += ["", "## Defect-memory preflight", "",
              f"Read all {brief['defect_memory_count']} recorded lessons in `data/lessons.jsonl`; every applicable prevention rule is mandatory.",
              "", "## One-variable rule", "", brief["one_variable_rule"]]
    return "\n".join(lines) + "\n"


def write_brief(video_type="longform", production_key=None, db_path=None):
    brief = generate(video_type, production_key, db_path)
    BRIEF_ROOT.mkdir(parents=True, exist_ok=True)
    stamp = brief["generated_at"][:10]
    stem = f"{stamp}-{production_key or video_type}"
    json_path = BRIEF_ROOT / f"{stem}.json"
    md_path = BRIEF_ROOT / f"{stem}.md"
    json_path.write_text(json.dumps(brief, indent=2))
    md_path.write_text(markdown(brief))
    return brief, json_path, md_path


def latest_brief(video_type="longform"):
    files = sorted(BRIEF_ROOT.glob(f"*-{video_type}.json")) + sorted(BRIEF_ROOT.glob(f"*-*{video_type}*.json"))
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-type", choices=["longform", "short"], default="longform")
    ap.add_argument("--production-key")
    ap.add_argument("--db")
    args = ap.parse_args()
    brief, jp, mp = write_brief(args.video_type, args.production_key, args.db)
    print(markdown(brief))
    print("written:", mp)
    print("json:", jp)


if __name__ == "__main__":
    main()
