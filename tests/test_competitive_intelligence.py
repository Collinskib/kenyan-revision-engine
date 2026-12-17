import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import competitive_intelligence
import experiments
import innovation_evaluator
import intelligence_store
import learning_analyst
import learning_db
import production_brief


def test_metadata_analysis_detects_specificity_and_active_recall():
    analysis = competitive_intelligence.analyze_metadata(
        "Can you solve these Grade 8 CBC End Term 2 2026 questions? 48 Questions With Answers",
        "0:00 Intro\n05:00 Question 1\n10:00 Question 2\n15:00 Question 3\n20:00 Question 4",
        ["cbc"], 1800,
    )
    assert analysis["grade"] == "8"
    assert analysis["question_count_in_title"] == 48
    assert analysis["packaging_specificity_count"] >= 5
    assert analysis["active_recall_language"]
    assert analysis["question_first_title"]
    assert analysis["chapter_count_in_description"] == 5


def test_comment_theme_detection_is_structured():
    themes = competitive_intelligence.comment_themes([
        "Please explain why option B is wrong",
        "You are too fast, please go step by step",
        "More questions please",
    ])
    keys = [theme[0][0] for theme in themes]
    assert "audience-demand-wrong-answers" in keys
    assert "audience-demand-slower-explanation" in keys
    assert "audience-demand-more-practice" in keys


def seed_observations(conn):
    for idx, (channel, video) in enumerate([
        ("c1", "v1"), ("c2", "v2"), ("c3", "v3"),
    ], 1):
        evidence = {
            "video_id": video, "channel_id": channel, "channel_title": channel,
            "title": f"Can you solve this revision challenge {idx}?",
            "view_count": 10000 * idx, "outperform_score": 1.5,
            "features": {"question_first_title": True, "active_recall_language": True},
        }
        intelligence_store.add_observation(
            conn, f"obs-active-{idx}", channel, video, "format-active-recall",
            "The packaging frames revision as a challenge or learner activity rather than a passive lecture.",
            evidence, "medium",
        )
        intelligence_store.add_observation(
            conn, f"obs-wrong-{idx}", channel, video, "audience-demand-wrong-answers",
            "Learners explicitly ask for explanations of wrong answers or why distractors are incorrect.",
            {**evidence, "examples": ["why is B wrong?"]}, "medium",
        )
    conn.commit()


def test_evaluator_creates_improvement_cards_and_immediate_candidates(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    seed_observations(conn)
    conn.close()
    out = innovation_evaluator.evaluate(db)
    ideas = {i["idea_id"]: i for i in out["ideas"]}
    assert "idea-format-active-recall" in ideas
    assert ideas["idea-format-active-recall"]["status"] == "awaiting-experiment"
    assert ideas["idea-format-active-recall"]["integration_level"] == "experimental"
    assert ideas["idea-format-active-recall"]["priority_score"] > 0
    assert "idea-audience-demand-wrong-answers" in ideas
    assert ideas["idea-audience-demand-wrong-answers"]["status"] == "approved-immediate"
    conn = learning_db.connect(db)
    tech = conn.execute("SELECT * FROM technique_knowledge WHERE source_idea_id='idea-audience-demand-wrong-answers'").fetchone()
    assert tech is not None
    assert tech["status"] == "candidate"
    conn.close()


def test_experiment_creation_links_idea_and_technique(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    seed_observations(conn)
    conn.close()
    innovation_evaluator.evaluate(db)
    eid = innovation_evaluator.create_experiment("idea-format-active-recall", db)
    conn = learning_db.connect(db)
    exp = conn.execute("SELECT * FROM experiments WHERE experiment_id=?", (eid,)).fetchone()
    idea = conn.execute("SELECT * FROM improvement_ideas WHERE idea_id='idea-format-active-recall'").fetchone()
    tech = conn.execute("SELECT * FROM technique_knowledge WHERE source_idea_id='idea-format-active-recall'").fetchone()
    assert exp is not None
    assert idea["status"] == "testing"
    assert idea["experiment_id"] == eid
    assert tech["status"] == "testing"
    conn.close()

    brief = production_brief.generate("longform", "cfg-test", db)
    assert brief["controlled_experiment_production_config"] == {"hook_style": "question-first-prediction-pause"}


def test_learning_analyst_promotes_only_evidence_backed_low_risk_techniques(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    seed_observations(conn)
    conn.close()
    innovation_evaluator.evaluate(db)
    eid = innovation_evaluator.create_experiment("idea-format-active-recall", db)
    conn = learning_db.connect(db)
    for vid, pct in [("c1", 40), ("c2", 41), ("c3", 42), ("e1", 50), ("e2", 51), ("e3", 52)]:
        learning_db.upsert_snapshot(conn, vid, "2026-12-16", "2026-12-01", "2026-12-16", {"first_30s_retention": pct})
    conn.commit(); conn.close()
    # first_30s_retention is retention-derived in production; use a metric stored in snapshots for this unit test.
    conn = learning_db.connect(db)
    conn.execute("UPDATE experiments SET primary_metric='averageViewPercentage' WHERE experiment_id=?", (eid,))
    for vid, pct in [("c1", 40), ("c2", 41), ("c3", 42), ("e1", 50), ("e2", 51), ("e3", 52)]:
        learning_db.upsert_snapshot(conn, vid, "2026-12-16", "2026-12-01", "2026-12-16", {"averageViewPercentage": pct})
    experiments.assign_videos(conn, eid, ["c1", "c2", "c3"], ["e1", "e2", "e3"])
    conn.commit(); conn.close()
    out = learning_analyst.review_experiments(db)
    assert out["reviews"][0]["knowledge_update"].startswith("promoted-to-proven")
    conn = learning_db.connect(db)
    tech = conn.execute("SELECT * FROM technique_knowledge WHERE source_idea_id='idea-format-active-recall'").fetchone()
    constraints = json.loads(tech["constraints_json"])
    assert tech["status"] == "proven"
    assert constraints["auto_apply"] is True
    conn.close()


def test_production_brief_separates_automatic_experimental_and_strategic(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    monkeypatch.setattr(production_brief, "BRIEF_ROOT", tmp_path / "briefs")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    seed_observations(conn)
    conn.close()
    innovation_evaluator.evaluate(db)
    brief, json_path, md_path = production_brief.write_brief("longform", "test-production", db)
    assert brief["one_variable_rule"]
    assert brief["experimental_candidates_not_yet_proven"]
    assert any(x.startswith("Never invent or weaken correct answers") for x in brief["educational_non_negotiables"])
    assert json_path.exists() and md_path.exists()
    assert "No competitor-derived technique" in md_path.read_text() or "Automatic proven" in md_path.read_text()


def test_transcript_analysis_detects_prediction_pause_distractors_and_cta_placement():
    segments = [
        {"text": "Can you solve this question? Pause and try it now.", "start": 0, "duration": 5},
        {"text": "Option B is not correct because it ignores the main process.", "start": 20, "duration": 6},
        {"text": "Look at this diagram and compare the two examples.", "start": 30, "duration": 6},
        {"text": "As you can see, the correct answer follows.", "start": 40, "duration": 5},
        {"text": "Subscribe for more revision practice.", "start": 55, "duration": 5},
    ]
    analysis = competitive_intelligence.analyze_transcript(segments, 60)
    assert analysis["available"]
    assert analysis["opening_type"] == "question-or-challenge-first"
    assert analysis["prediction_pause_cues"] >= 1
    assert analysis["distractor_explanation_cues"] >= 1
    assert analysis["visual_cue_count"] >= 2
    assert analysis["cta_in_final_45"] >= 1



def test_competitor_activation_is_not_erased_by_candidate_video_analysis(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    intelligence_store.upsert_competitor(conn, {"channel_id": "c1", "channel_title": "Channel", "active": 1})
    intelligence_store.upsert_competitor(conn, {"channel_id": "c1", "channel_title": "Channel", "active": 0})
    row = conn.execute("SELECT active FROM competitors WHERE channel_id='c1'").fetchone()
    assert row["active"] == 1
    conn.close()


def test_create_experiment_rejects_unapproved_variable_overlap(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    seed_observations(conn)
    experiments.create(conn, "Existing hook test", "hook_style", {}, {}, "first_30s_retention", experiment_id="exp-existing-hook")
    conn.commit(); conn.close()
    innovation_evaluator.evaluate(db)
    with pytest.raises(SystemExit, match="active experiment conflict"):
        innovation_evaluator.create_experiment("idea-format-active-recall", db)



def test_thumbnail_pattern_inference_is_comparative_and_cautious():
    rows = []
    for idx, (score, salience) in enumerate([(0.5, 0.8), (0.6, 0.9), (1.5, 1.6), (1.8, 1.7)], 1):
        rows.append({
            "video_id": f"v{idx}", "channel_id": "c1", "channel_title": "Channel",
            "title": f"Video {idx}", "view_count": idx * 100, "duration_s": 100,
            "outperform_score": score, "metrics": {"viewsPerDay": score},
            "analysis": {"thumbnail": {"available": True, "visual_salience_score": salience}, "thumbnail_path": f"thumb{idx}.jpg"},
        })
    observations = competitive_intelligence.infer_thumbnail_pattern_observations(rows)
    assert len(observations) == 1
    assert observations[0]["observation_type"] == "thumbnail-visual-salience-pattern"
    assert observations[0]["evidence"]["direction"] == "higher"
    assert "not proof" in observations[0]["observation"]


def test_evaluator_rejects_transcript_interrogatives_without_active_recall_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    for idx in range(3):
        evidence = {
            "video_id": f"v{idx}", "channel_id": f"c{idx}", "channel_title": f"Channel {idx}",
            "title": f"Grade 10 placement update {idx}", "view_count": 1000,
            "features": {"active_recall_language": False, "question_first_title": False},
            "first_30s_excerpt": "kwani haijafunguka? ngoja. lakini leo mpaka tarehe 19.",
            "transcript_analysis": {"opening_type": "question-or-challenge-first", "prediction_pause_cues": 0},
        }
        intelligence_store.add_observation(
            conn, f"obs-false-{idx}", f"c{idx}", f"v{idx}", "format-active-recall",
            "Transcript analysis supports a question/challenge-led opening rather than a long channel introduction.",
            evidence, "medium",
        )
    conn.commit(); conn.close()
    out = innovation_evaluator.evaluate(db)
    assert not any(i["idea_id"] == "idea-format-active-recall" and len(i["evidence"].get("supporting_observations", [])) >= 3 for i in out["ideas"])


def test_superseded_experiment_leaves_active_pool_without_being_rejected(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    experiments.create(conn, "old hook test", "hook_style", {}, {}, "first_30s_retention", experiment_id="exp-old")
    out = experiments.supersede(conn, "exp-old", "replaced by a cleaner controlled design", "exp-new")
    row = conn.execute("SELECT decision,confidence,results_json FROM experiments WHERE experiment_id='exp-old'").fetchone()
    assert out["decision"] == "superseded"
    assert row["decision"] == "superseded"
    assert row["decision"] != "rejected"
    assert json.loads(row["results_json"])["replacement_experiment_id"] == "exp-new"
    conn.close()


def test_competitor_video_refresh_preserves_prior_transcript_and_thumbnail_analysis(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    base = {"video_id": "v1", "channel_id": "c1", "channel_title": "Channel", "title": "Video",
            "analysis": {"transcript": {"available": True}, "thumbnail": {"available": True}}}
    intelligence_store.upsert_competitor_video(conn, base)
    intelligence_store.upsert_competitor_video(conn, {**base, "analysis": {"grade": "8"}})
    row = conn.execute("SELECT analysis_json FROM competitor_videos WHERE video_id='v1'").fetchone()
    analysis = json.loads(row["analysis_json"])
    assert analysis["transcript"]["available"] is True
    assert analysis["thumbnail"]["available"] is True
    assert analysis["grade"] == "8"
    conn.close()


def test_non_educational_channel_content_does_not_create_format_observations():
    analysis = competitive_intelligence.analyze_metadata(
        "10 Businesses to Earn Kshs 500,000 in 2027", "business ideas and entrepreneurship", ["business"], 600,
    )
    assert analysis["education_relevant"] is False
    row = {
        "video_id": "biz1", "channel_id": "c1", "channel_title": "Channel", "title": "10 Businesses to Earn Kshs 500,000 in 2027",
        "description": "business ideas and entrepreneurship", "view_count": 10000, "duration_s": 600,
        "analysis": analysis, "metrics": {},
    }
    assert competitive_intelligence.infer_observations(row, 5000, 100000, []) == []


def test_unsupported_competitive_idea_becomes_evidence_stale_not_production_guidance(tmp_path, monkeypatch):
    monkeypatch.setattr(intelligence_store, "INTEL_ROOT", tmp_path / "intel")
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    seed_observations(conn)
    intelligence_store.upsert_idea(conn, {
        "idea_id": "idea-nonexistent-pattern", "title": "Unsupported pattern", "observation": "old",
        "proposed_adaptation": "old", "integration_points": [], "expected_benefit": "old",
        "evidence": {}, "status": "awaiting-experiment", "confidence": "low", "risk_level": "low",
        "feasibility_score": 0.5, "impact_score": 0.5, "priority_score": 50,
        "source": "competitive-intelligence", "integration_level": "experimental",
    })
    conn.commit(); conn.close()
    innovation_evaluator.evaluate(db)
    conn = learning_db.connect(db)
    row = conn.execute("SELECT status FROM improvement_ideas WHERE idea_id='idea-nonexistent-pattern'").fetchone()
    assert row["status"] == "evidence-stale"
    conn.close()


def test_education_system_news_is_not_treated_as_teaching_format_evidence():
    analysis = competitive_intelligence.analyze_metadata(
        "How to check your KJSEA Results", "placement results portal update", ["education"], 600,
    )
    assert analysis["education_relevant"] is True
    assert analysis["learning_content_relevant"] is False
