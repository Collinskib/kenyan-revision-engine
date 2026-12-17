"""Innovation evaluator: turn competitive observations into scored improvement cards.

The evaluator deliberately separates:
- discovered ideas (not yet prioritized),
- ideas awaiting or undergoing experiments,
- immediate low-risk script-level improvements,
- strategic changes requiring human approval.

It never copies competitors wholesale and never declares a winner without evidence.
"""
import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import competitive_intelligence
import experiments
import intelligence_store
import learning_db
import learning_report

ROOT = Path(__file__).resolve().parent.parent

TYPE_ALIASES = {
    # Transcript-confirmed versions strengthen the canonical ideas instead of
    # creating duplicate competing cards.
    "pedagogy-prediction-pause": "format-active-recall",
    "pedagogy-distractor-explanation": "audience-demand-wrong-answers",
}


TEMPLATES = {
    "packaging-specificity": {
        "title": "Specific exam packaging",
        "adaptation": "Make titles and thumbnails state the exact grade, paper type, term/year, answer promise and question count where truthful, instead of generic revision wording.",
        "integration_points": ["title", "thumbnail", "description"],
        "benefit": "Improve honest click appeal and learner expectation matching without clickbait.",
        "risk": "low", "feasibility": 0.9, "integration": "experimental", "educational_value": 0.55,
        "variable": "packaging_specificity",
        "control": {"packaging": "current-grade-subject-title"},
        "experimental": {"packaging": "specific-grade-term-year-answers-question-count"},
        "primary_metric": "impressionClickThroughRate",
        "secondary_metrics": ["averageViewPercentage", "views"],
        "hypothesis": "More specific honest exam packaging improves qualified clicks without reducing completion.",
    },
    "format-active-recall": {
        "title": "Prediction-first active recall",
        "adaptation": "Open with the learner-facing question or challenge immediately, then include a short prediction pause before the answer reveal.",
        "integration_points": ["opening hook", "question presentation", "countdown", "answer reveal"],
        "benefit": "Increase active participation and reduce passive early exits.",
        "risk": "low", "feasibility": 0.85, "integration": "experimental", "educational_value": 0.9,
        "variable": "hook_style",
        "control": {"hook": "score-challenge-orientation"},
        "experimental": {"hook": "question-first-prediction-pause"},
        "primary_metric": "first_30s_retention",
        "secondary_metrics": ["averageViewPercentage", "answer_reveal_retention"],
        "hypothesis": "Question-first openings with prediction pauses improve early retention and answer-reveal engagement.",
    },
    "structure-chaptered-walkthrough": {
        "title": "Chaptered long-form navigation",
        "adaptation": "Maintain accurate YouTube chapters and make section transitions explicit so learners can navigate to relevant questions without abandoning the video.",
        "integration_points": ["description chapters", "section transitions", "question presentation"],
        "benefit": "Improve usability of long revision videos and reduce frustration-driven abandonment.",
        "risk": "low", "feasibility": 0.95, "integration": "experimental", "educational_value": 0.8,
        "variable": "chapter_navigation",
        "control": {"chapters": "standard"},
        "experimental": {"chapters": "explicit-section-navigation-and-on-screen-progress"},
        "primary_metric": "averageViewPercentage",
        "secondary_metrics": ["estimatedMinutesWatched", "section_transition_retention"],
        "hypothesis": "Clearer chapter and progress orientation improves completion of long revision walkthroughs.",
    },
    "format-short-challenge": {
        "title": "Compressed challenge Short",
        "adaptation": "Use a single understandable challenge or tightly scoped rapid-fire set in Shorts, with the question visible immediately rather than a branded introduction.",
        "integration_points": ["Shorts hook", "question layout", "answer reveal"],
        "benefit": "Increase feed comprehension and stayed-to-watch behavior.",
        "risk": "low", "feasibility": 0.9, "integration": "experimental", "educational_value": 0.8,
        "variable": "shorts_hook_style",
        "control": {"hook": "current-challenge"},
        "experimental": {"hook": "immediate-visible-question"},
        "primary_metric": "averageViewPercentage",
        "secondary_metrics": ["engagedViews", "views", "likes"],
        "hypothesis": "Immediate visible-question openings improve Shorts completion compared with slower hooks.",
    },
    "format-comprehensive-walkthrough": {
        "title": "Complete-paper study resource framing",
        "adaptation": "When a video genuinely covers a complete paper, frame it as a comprehensive study resource with exact question coverage and navigable sections.",
        "integration_points": ["format selection", "title", "description", "section structure"],
        "benefit": "Position long videos as revision resources rather than passive content.",
        "risk": "medium", "feasibility": 0.65, "integration": "strategic", "educational_value": 0.85,
        "variable": "longform_format_frame",
        "control": {"format": "mixed revision walkthrough"},
        "experimental": {"format": "complete-paper-study-resource"},
        "primary_metric": "estimatedMinutesWatched",
        "secondary_metrics": ["averageViewPercentage", "subscribersGained"],
        "hypothesis": "Complete-paper resource framing produces more useful watch time than mixed revision framing.",
    },
    "audience-demand-wrong-answers": {
        "title": "Distractor explanation upgrade",
        "adaptation": "Explain why tempting wrong options are incorrect, while keeping the explanation concise and never padding runtime.",
        "integration_points": ["scriptwriting", "elimination beats", "answer explanation"],
        "benefit": "Directly addresses learner confusion and improves educational value.",
        "risk": "low", "feasibility": 0.95, "integration": "immediate", "educational_value": 1.0,
        "variable": "elimination_depth",
        "control": {"elimination": "brief-or-combined"},
        "experimental": {"elimination": "concise-distractor-reasoning"},
        "primary_metric": "averageViewPercentage",
        "secondary_metrics": ["comments", "scene_retention_at_elimination"],
        "hypothesis": "Concise distractor explanations improve learning value without hurting completion.",
    },
    "audience-demand-slower-explanation": {
        "title": "Progressive visual explanation segments",
        "adaptation": "Split long explanations into two or three progressive visual teaching moments, each with one clear idea and a matching visual.",
        "integration_points": ["scriptwriting", "visual teaching beats", "pacing"],
        "benefit": "Reduce cognitive overload and make difficult concepts easier to follow.",
        "risk": "low", "feasibility": 0.8, "integration": "experimental", "educational_value": 1.0,
        "variable": "explanation_segmentation",
        "control": {"explanation": "two-beat-current"},
        "experimental": {"explanation": "three-progressive-visual-beats"},
        "primary_metric": "averageViewPercentage",
        "secondary_metrics": ["explanation_scene_retention", "comments"],
        "hypothesis": "Progressive visual explanation beats improve comprehension and retention compared with denser explanation blocks.",
    },
    "audience-demand-more-practice": {
        "title": "Practice-series pathway",
        "adaptation": "Turn related questions into a predictable practice series and connect Shorts to the relevant comprehensive long-form paper.",
        "integration_points": ["content calendar", "end screens", "description links", "Shorts relationship metadata"],
        "benefit": "Increase repeat study value without repetitive promotion.",
        "risk": "low", "feasibility": 0.85, "integration": "immediate", "educational_value": 0.85,
        "variable": "practice_pathway",
        "control": {"relationship": "single-video"},
        "experimental": {"relationship": "short-to-longform-practice-pathway"},
        "primary_metric": "subscribersGained",
        "secondary_metrics": ["views", "returning-viewer-behavior-if-available"],
        "hypothesis": "A clear practice pathway increases repeat study and subscriber conversion.",
    },
    "thumbnail-visual-salience-pattern": {
        "title": "Evidence-tested thumbnail visual salience",
        "adaptation": "Test thumbnail contrast, legibility and composition as a controlled packaging variable; do not assume busier or brighter is always better.",
        "integration_points": ["thumbnail", "packaging", "title-thumbnail system"],
        "benefit": "Improve honest click appeal using evidence rather than copying competitor thumbnail designs.",
        "risk": "medium", "feasibility": 0.8, "integration": "experimental", "educational_value": 0.45,
        "variable": "thumbnail_visual_salience",
        "control": {"thumbnail": "current-research-led"},
        "experimental": {"thumbnail": "high-legibility-contrast-composition-variant"},
        "primary_metric": "impressionClickThroughRate",
        "secondary_metrics": ["views", "averageViewPercentage"],
        "hypothesis": "A more legible high-contrast thumbnail composition improves qualified CTR when compared against the current research-led thumbnail system.",
    },
    "presentation-visual-cueing": {
        "title": "Visually anchored explanations",
        "adaptation": "Anchor concept explanations in concrete visual examples, diagrams, comparisons or demonstrations instead of narration-only teaching beats.",
        "integration_points": ["visual teaching beats", "storyboard", "image selection", "explanation structure"],
        "benefit": "Make abstract concepts easier to follow and increase the educational value of explanation segments.",
        "risk": "medium", "feasibility": 0.65, "integration": "experimental", "educational_value": 0.95,
        "variable": "visual_teaching_style",
        "control": {"visual_teaching": "current-pixabay-support"},
        "experimental": {"visual_teaching": "diagram-comparison-example-anchored"},
        "primary_metric": "averageViewPercentage",
        "secondary_metrics": ["explanation_scene_retention", "comments"],
        "hypothesis": "Visually anchored explanation beats improve comprehension and retention compared with loosely relevant supporting images.",
    },
    "cta-end-loaded": {
        "title": "End-loaded natural channel prompt",
        "adaptation": "Keep the opening focused on the learning challenge and place a short natural follow/subscribe prompt after the educational payoff.",
        "integration_points": ["opening hook", "outro", "channel-following prompt"],
        "benefit": "Reduce early interruption while preserving a non-repetitive discovery pathway.",
        "risk": "low", "feasibility": 1.0, "integration": "immediate", "educational_value": 0.7,
        "variable": "cta_placement",
        "control": {"cta": "current-outro"},
        "experimental": {"cta": "after-educational-payoff-only"},
        "primary_metric": "first_30s_retention",
        "secondary_metrics": ["subscribersGained", "averageViewPercentage"],
        "hypothesis": "Removing channel promotion from the opening improves early retention without materially reducing subscriber conversion.",
    },
    "audience-appreciation-clarity": {
        "title": "Clarity-first explanation constraint",
        "adaptation": "Prefer simple direct explanations, explicit examples and learner-friendly wording over clever or fast-paced presentation.",
        "integration_points": ["scriptwriting", "narration", "QA review"],
        "benefit": "Protect the core educational differentiator: understandable teaching.",
        "risk": "low", "feasibility": 1.0, "integration": "immediate", "educational_value": 1.0,
        "variable": "explanation_clarity",
        "control": {"style": "current"},
        "experimental": {"style": "clarity-first-simple-progressive"},
        "primary_metric": "averageViewPercentage",
        "secondary_metrics": ["comments", "likes"],
        "hypothesis": "Clearer explanations improve satisfaction without requiring faster pacing.",
    },
}


def load_observations(conn):
    rows = intelligence_store.rows(conn, "SELECT * FROM competitor_observations")
    for row in rows:
        row["evidence"] = json.loads(row.get("evidence_json") or "{}")
    return rows


def alignment_scores(report):
    """Map idea types to own-channel weaknesses when evidence exists.

    With immature analytics this returns neutral scores rather than pretending
    we know what the audience needs. That is intentional.
    """
    bench = report.get("benchmarks") or {}
    has_period = bool(bench)
    scores = defaultdict(lambda: 0.5)
    if not has_period:
        return scores, "neutral-no-own-period-analytics"
    ctr = bench.get("impressionClickThroughRate")
    avp = bench.get("averageViewPercentage")
    if ctr is not None and ctr < 4:
        scores["packaging-specificity"] = 0.9
        scores["format-comprehensive-walkthrough"] = 0.65
    if avp is not None and avp < 40:
        for k in ["format-active-recall", "audience-demand-slower-explanation", "structure-chaptered-walkthrough", "format-short-challenge"]:
            scores[k] = 0.85
    return scores, "aligned-to-benchmarks" if has_period else "neutral"


def score_group(obs_type, items, report):
    template = TEMPLATES.get(obs_type)
    if not template:
        return None
    evidence_items = [i.get("evidence") or {} for i in items]
    channels = {i.get("channel_id") or (i.get("evidence") or {}).get("channel_id") for i in items}
    channels.discard(None)
    videos = [i.get("video_id") or (i.get("evidence") or {}).get("video_id") for i in items]
    videos = [v for v in videos if v]
    outliers = []
    for e in evidence_items:
        try:
            if e.get("outperform_score"):
                outliers.append(float(e["outperform_score"]))
        except Exception:
            pass
    replication = min(1.0, len(channels) / 3)
    volume = min(1.0, len(videos) / 5)
    outlier_score = min(1.0, (sum(outliers) / len(outliers)) / 1.8) if outliers else 0.45
    confidence_bonus = {"high": 1.0, "medium": 0.8, "low": 0.55}
    mean_conf = sum(confidence_bonus.get((i.get("confidence") or "low").split("-")[0], 0.55) for i in items) / len(items)
    evidence_strength = round((0.35 * replication + 0.25 * volume + 0.25 * outlier_score + 0.15 * mean_conf), 3)
    align, align_mode = alignment_scores(report)
    alignment = align[obs_type]
    educational = template["educational_value"]
    feasibility = template["feasibility"]
    risk_penalty = {"low": 0, "medium": 8, "high": 18}.get(template["risk"], 8)
    impact = round(0.5 * educational + 0.3 * alignment + 0.2 * evidence_strength, 3)
    priority = round(100 * (0.38 * evidence_strength + 0.27 * impact + 0.2 * feasibility + 0.15 * alignment) - risk_penalty, 1)
    # Confidence is capped by the quality of the underlying observations. A
    # pattern inferred only from public titles/metadata can be a useful lead,
    # but it is not high-confidence causal evidence.
    if mean_conf < 0.65:
        confidence = "low"
    elif evidence_strength >= 0.75 and mean_conf >= 0.8:
        confidence = "high"
    elif evidence_strength >= 0.55:
        confidence = "medium"
    else:
        confidence = "low"

    examples = []
    seen_examples = set()
    for i in items:
        e = i.get("evidence") or {}
        dedupe_key = (i.get("video_id"), i.get("observation_type"))
        if dedupe_key in seen_examples:
            continue
        seen_examples.add(dedupe_key)
        examples.append({
            "video_id": i.get("video_id"), "channel_title": e.get("channel_title"), "title": e.get("title"),
            "view_count": e.get("view_count"), "outperform_score": e.get("outperform_score"),
            "confidence": i.get("confidence"),
        })
        if len(examples) >= 5:
            break
    idea_id = "idea-" + obs_type.replace("_", "-")
    status = "approved-immediate" if template["integration"] == "immediate" else "awaiting-experiment" if template["integration"] == "experimental" else "requires-human-approval"
    return {
        "idea_id": idea_id,
        "title": template["title"],
        "observation": items[0].get("observation"),
        "proposed_adaptation": template["adaptation"],
        "integration_points": template["integration_points"],
        "expected_benefit": template["benefit"],
        "status": status,
        "confidence": confidence,
        "risk_level": template["risk"],
        "integration_level": template["integration"],
        "feasibility_score": feasibility,
        "impact_score": impact,
        "priority_score": priority,
        "source": "competitive-intelligence",
        "evidence": {
            "observation_count": len(items),
            "unique_channels": len(channels),
            "evidence_strength": evidence_strength,
            "alignment_mode": align_mode,
            "example_videos": examples,
            "experiment_design": {
                "hypothesis": template["hypothesis"],
                "variable": template["variable"],
                "control": template["control"],
                "experimental": template["experimental"],
                "primary_metric": template["primary_metric"],
                "secondary_metrics": template["secondary_metrics"],
                "minimum_evidence": "at least 2 comparable videos per group unless the metric is educational QA-only",
            },
        },
    }


def write_opportunity_markdown(ideas, path):
    """Render improvement cards in the human review format requested for the library."""
    lines = [
        "# Improvement opportunities",
        "",
        "These are hypotheses and original adaptations informed by public competitor evidence. They are not instructions to copy competitors or automatically rewrite production templates.",
        "",
    ]
    for idx, idea in enumerate(ideas, 1):
        ev = idea.get("evidence") or {}
        design = ev.get("experiment_design") or {}
        examples = ev.get("example_videos") or []
        lines += [
            f"## Improvement opportunity #{idx:03d}: {idea.get('title')}",
            "",
            f"Status: `{idea.get('status')}` · Integration: `{idea.get('integration_level')}` · Confidence: **{idea.get('confidence')}** · Priority: **{idea.get('priority_score')}**",
            "",
            "### Observation",
            idea.get("observation") or "",
            "",
            "### Public evidence",
        ]
        for ex in examples[:5]:
            lines.append(f"- `{ex.get('video_id')}` — {ex.get('channel_title')}: “{ex.get('title')}” ({ex.get('view_count')} public views; confidence {ex.get('confidence')})")
        if not examples:
            lines.append("- No public examples attached.")
        lines += [
            "",
            "### Proposed original adaptation",
            idea.get("proposed_adaptation") or "",
            "",
            "### Where it integrates",
            ", ".join(idea.get("integration_points") or []),
            "",
            "### Expected benefit",
            idea.get("expected_benefit") or "",
            "",
            "### Experiment design",
            f"- Hypothesis: {design.get('hypothesis')}",
            f"- Variable: `{design.get('variable')}`",
            f"- Primary metric: `{design.get('primary_metric')}`",
            f"- Secondary metrics: {', '.join(design.get('secondary_metrics') or [])}",
            f"- Minimum evidence: {design.get('minimum_evidence')}",
            "",
        ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines).strip() + "\n")


def evidence_is_educational(evidence):
    """Respect stored relevance, with a title-only backstop for legacy rows."""
    features = evidence.get("features") or {}
    if features.get("learning_content_relevant") is not None:
        return bool(features.get("learning_content_relevant"))
    if features.get("education_relevant") is False:
        return False
    title = evidence.get("title") or ""
    if not title:
        return True
    return bool(competitive_intelligence.analyze_metadata(title, "", [], evidence.get("duration_s")).get("learning_content_relevant"))


def evaluate(db_path=None, write=True):
    conn = learning_db.connect(db_path)
    observations = load_observations(conn)
    report = learning_report.generate(db_path)
    grouped = defaultdict(list)
    for obs in observations:
        obs_type = obs.get("observation_type")
        evidence = obs.get("evidence") or {}
        features = evidence.get("features") or {}
        # Do not let non-educational videos from a broadly relevant channel
        # contaminate teaching-format evidence. Missing relevance means the row
        # predates the classifier and is evaluated with the other safeguards.
        if not evidence_is_educational(evidence):
            continue
        # Defensive filter for rows produced before the classifier was fixed:
        # interrogative titles alone are not evidence of interactive recall.
        if obs_type == "format-active-recall":
            transcript = ((evidence.get("features") or {}).get("transcript") or evidence.get("transcript_analysis") or {})
            first30 = (evidence.get("first_30s_excerpt") or "").lower()
            explicit_transcript_cue = bool(
                transcript.get("interactive_opening_cues") or transcript.get("prediction_pause_cues") or
                any(x in first30 for x in ["can you", "solve this", "choose your answer", "try it", "try this", "your turn", "comment your answer"])
            )
            if not (features.get("active_recall_language") or explicit_transcript_cue):
                continue
        grouped[TYPE_ALIASES.get(obs_type, obs_type)].append(obs)
    ideas = []
    for obs_type, items in sorted(grouped.items()):
        idea = score_group(obs_type, items, report)
        if idea:
            existing = conn.execute("SELECT status,experiment_id FROM improvement_ideas WHERE idea_id=?", (idea["idea_id"],)).fetchone()
            if existing:
                existing_status = existing["status"]
                existing_experiment = existing["experiment_id"]
                # Re-running evaluation must never erase lifecycle progress. New
                # evidence can update scores/evidence, but experiment state is
                # owned by the experiment and learning-analyst workflow.
                if existing_status in {"testing", "proven", "rejected"}:
                    idea["status"] = existing_status
                    idea["experiment_id"] = existing_experiment
                elif existing_experiment:
                    idea["status"] = "testing"
                    idea["experiment_id"] = existing_experiment
            intelligence_store.upsert_idea(conn, idea)
            ideas.append(idea)
            if idea["integration_level"] == "immediate":
                tech_id = "tech-" + idea["idea_id"].replace("idea-", "")
                existing_tech = conn.execute("SELECT status FROM technique_knowledge WHERE technique_id=?", (tech_id,)).fetchone()
                tech_status = existing_tech["status"] if existing_tech and existing_tech["status"] in {"testing", "proven", "rejected"} else "candidate"
                intelligence_store.upsert_technique(conn, {
                    "technique_id": tech_id,
                    "title": idea["title"],
                    "status": tech_status,
                    "guidance": idea["proposed_adaptation"],
                    "constraints": {"risk_level": idea["risk_level"], "auto_apply": False,
                                    "eligible_for_individual_scripts": True,
                                    "reason": "immediate ideas may guide individual scripts but still require measurement before becoming permanent rules"},
                    "evidence": idea["evidence"],
                    "source_idea_id": idea["idea_id"],
                })
    current_ids = {i["idea_id"] for i in ideas}
    stale_rows = conn.execute("""
      SELECT idea_id,status FROM improvement_ideas
      WHERE source='competitive-intelligence'
        AND status IN ('discovered','evaluated','awaiting-experiment','approved-immediate','requires-human-approval')
    """).fetchall()
    for row in stale_rows:
        if row["idea_id"] not in current_ids:
            conn.execute("UPDATE improvement_ideas SET status='evidence-stale', updated_at=? WHERE idea_id=?",
                         (intelligence_store.now(), row["idea_id"]))
            conn.execute("""UPDATE technique_knowledge SET status='evidence-stale', updated_at=?
                            WHERE source_idea_id=? AND status='candidate'""",
                         (intelligence_store.now(), row["idea_id"]))
    ideas.sort(key=lambda x: x.get("priority_score") or 0, reverse=True)
    conn.commit()
    summary = intelligence_store.export_state(conn) if write else {}
    if write:
        out = {"generated_at": str(date.today()), "ideas": ideas,
               "guardrail": "These cards are hypotheses/adaptations, not instructions to copy competitors."}
        path = intelligence_store.INTEL_ROOT / "discoveries/opportunity-reports" / f"opportunities-{date.today()}.json"
        intelligence_store.dump_json(path, out)
        write_opportunity_markdown(ideas, path.with_suffix(".md"))
    conn.close()
    return {"ideas": ideas, "export": summary}


def create_experiment(idea_id, db_path=None, allow_overlap=False):
    conn = learning_db.connect(db_path)
    row = conn.execute("SELECT * FROM improvement_ideas WHERE idea_id=?", (idea_id,)).fetchone()
    if not row:
        conn.close()
        raise KeyError(f"unknown idea {idea_id}")
    idea = dict(row)
    evidence = json.loads(idea.get("evidence_json") or "{}")
    design = evidence.get("experiment_design") or {}
    if idea.get("integration_level") == "strategic":
        raise SystemExit("strategic ideas require human approval before experiment creation")
    variable = design.get("variable") or "production_variable"
    experiment_id = "exp-" + idea_id.replace("idea-", "")[:42]
    overlapping = conn.execute("""
      SELECT experiment_id FROM experiments
      WHERE variable=? AND experiment_id<>? AND (decision IS NULL OR decision='in-progress')
    """, (variable, experiment_id)).fetchall()
    if overlapping and not allow_overlap:
        ids = ", ".join(r["experiment_id"] for r in overlapping)
        conn.close()
        raise SystemExit(f"active experiment conflict for variable '{variable}': {ids}; use --allow-overlap only with an explicit assignment rationale")
    existing = conn.execute("SELECT experiment_id FROM experiments WHERE experiment_id=?", (experiment_id,)).fetchone()
    if not existing:
        experiments.create(conn, design.get("hypothesis") or idea.get("proposed_adaptation"),
                           variable,
                           design.get("control") or {}, design.get("experimental") or {},
                           design.get("primary_metric") or "averageViewPercentage",
                           design.get("secondary_metrics") or [], experiment_id=experiment_id)
    conn.execute("UPDATE improvement_ideas SET status='testing', experiment_id=?, updated_at=? WHERE idea_id=?",
                 (experiment_id, intelligence_store.now(), idea_id))
    intelligence_store.upsert_technique(conn, {
        "technique_id": "tech-" + idea_id.replace("idea-", ""),
        "title": idea["title"],
        "status": "testing",
        "guidance": idea["proposed_adaptation"],
        "constraints": {"risk_level": idea.get("risk_level"), "auto_apply": False,
                        "experiment_id": experiment_id,
                        "do_not_make_permanent_until_validated": True},
        "evidence": evidence,
        "source_idea_id": idea_id,
    })
    conn.commit()
    intelligence_store.export_state(conn)
    conn.close()
    return experiment_id


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluate")
    c = sub.add_parser("create-experiment")
    c.add_argument("idea_id")
    c.add_argument("--allow-overlap", action="store_true")
    for p in (e, c):
        p.add_argument("--db")
    args = ap.parse_args()
    if args.cmd == "evaluate":
        out = evaluate(args.db)
        print(json.dumps({"ideas": len(out["ideas"]),
                          "top": [{k: i[k] for k in ["idea_id", "title", "status", "integration_level", "priority_score", "confidence"]} for i in out["ideas"][:10]],
                          "export": out["export"]}, indent=2))
    else:
        print(create_experiment(args.idea_id, args.db, allow_overlap=args.allow_overlap))


if __name__ == "__main__":
    main()
