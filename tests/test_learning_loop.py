import json
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import analytics_report
import experiments
import learning_db
import learning_report
import import_studio_export
import production_manifest
import performance_intelligence
import qa_gate


def test_learning_schema_and_scene_mapped_retention(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    learning_db.upsert_video(conn, {"video_id": "v1", "title": "Video", "duration_s": 100})
    learning_db.replace_scenes(conn, "v1", [
        {"scene_id": "intro", "start_s": 0, "end_s": 10, "scene_type": "intro"},
        {"scene_id": "q01-read", "start_s": 10, "end_s": 30, "question_number": 1, "scene_type": "question-presentation"},
        {"scene_id": "q01-answer", "start_s": 30, "end_s": 45, "question_number": 1, "scene_type": "answer-reveal"},
    ])
    learning_db.upsert_retention_point(conn, "v1", "2026-12-16", 0.2, 20, 0.82, 0.7, 3, 1)
    row = conn.execute("SELECT * FROM retention_segments").fetchone()
    assert row["scene_id"] == "q01-read"
    assert row["question_number"] == 1
    assert row["started_watching"] == 3
    conn.close()


def test_metric_row_normalization_and_merge():
    payload = {"columnHeaders": [{"name": "video"}, {"name": "views"}], "rows": [["v1", 10]]}
    rows = analytics_report.rows_as_dicts(payload)
    assert rows == [{"video": "v1", "views": 10}]
    merged = analytics_report.merge_metric_rows(rows, [{"video": "v1", "impressions": 100}])
    assert merged[0]["views"] == 10
    assert merged[0]["impressions"] == 100


def test_snapshot_persistence_and_empty_learning_report(tmp_path):
    db = tmp_path / "learning.sqlite"
    out = {
        "date": "2026-12-16", "window": ["2026-11-18", "2026-12-16"],
        "availability": {}, "videos": [{"video": "v1", "title": "One", "views": 12, "averageViewPercentage": 44.5}],
    }
    analytics_report.persist_report(out, db)
    report = learning_report.generate(db)
    assert report["snapshots"] == 1
    assert report["benchmarks"]["averageViewPercentage"] == 44.5
    assert report["scorecard"]["quality_requirements"]


def test_experiment_evaluation_requires_evidence(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    eid = experiments.create(conn, "Challenge hooks improve openings", "hook_style", {"hook": "standard"}, {"hook": "challenge"}, "averageViewPercentage")
    experiments.assign_videos(conn, eid, ["c1"], ["e1"])
    result = experiments.evaluate(conn, eid)
    assert result["decision"] == "inconclusive-insufficient-evidence"
    stored = conn.execute("SELECT decision,results_json FROM experiments WHERE experiment_id=?", (eid,)).fetchone()
    assert stored["decision"] == "in-progress"
    assert json.loads(stored["results_json"])["decision"] == "inconclusive-insufficient-evidence"
    conn.close()


def test_experiment_evaluation_positive_lift(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    for vid, pct in [("c1", 40), ("c2", 42), ("e1", 50), ("e2", 52)]:
        learning_db.upsert_snapshot(conn, vid, "2026-12-16", "2026-11-18", "2026-12-16", {"averageViewPercentage": pct})
    eid = experiments.create(conn, "Progressive reveals improve completion", "answer_reveal", {"reveal": "immediate"}, {"reveal": "progressive"}, "averageViewPercentage")
    experiments.assign_videos(conn, eid, ["c1", "c2"], ["e1", "e2"])
    result = experiments.evaluate(conn, eid)
    assert result["decision"] == "recommend-adoption-test"
    assert result["relative_lift"] > 0.2
    conn.close()


def test_studio_csv_import_normalizes_common_columns(tmp_path):
    csv_path = tmp_path / "studio.csv"
    csv_path.write_text(
        "Content,Video title,Views,Impressions,Impressions click-through rate (%),Average percentage viewed (%),Watch time (hours)\n"
        "abc123def45,My video,20,300,4.5,51.2,2.0\n"
    )
    db = tmp_path / "learning.sqlite"
    assert import_studio_export.import_export(csv_path, "2026-12-01", "2026-12-16", db_path=db) == 1
    conn = learning_db.connect(db)
    row = conn.execute("SELECT metrics_json, availability_json FROM performance_snapshots WHERE video_id='abc123def45'").fetchone()
    metrics = json.loads(row["metrics_json"])
    assert metrics["views"] == 20
    assert metrics["impressions"] == 300
    assert metrics["impressionClickThroughRate"] == 4.5
    assert metrics["estimatedMinutesWatched"] == 120
    assert json.loads(row["availability_json"])["source"] == "youtube_studio_csv"
    conn.close()


def test_scene_classifier_counts_and_answers():
    assert production_manifest.classify_scene("q01-read") == (1, "question-presentation")
    assert production_manifest.classify_scene("q01-count3") == (1, "countdown")
    assert production_manifest.classify_scene("s01-answer") == (31, "answer-reveal")
    assert production_manifest.classify_scene("intro") == (None, "intro")


def test_performance_intelligence_reports_data_gap_without_inventing_findings(tmp_path):
    db = tmp_path / "learning.sqlite"
    conn = learning_db.connect(db)
    learning_db.upsert_video(conn, {"video_id": "v1", "title": "One"})
    learning_db.upsert_snapshot(conn, "v1", "2026-12-16", "2026-12-01", "2026-12-16", {"lifetimeViews": 3})
    conn.close()
    out = performance_intelligence.generate(db)
    assert out["findings"][0]["type"] == "data-gap"
    assert out["findings"][0]["recommended_experiment"] == "none-do-not-change-format-yet"


def test_first_30s_retention_metric_is_derived_from_scene_curve(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    learning_db.upsert_video(conn, {"video_id": "v1", "duration_s": 100})
    learning_db.replace_scenes(conn, "v1", [{"scene_id": "intro", "start_s": 0, "end_s": 100}])
    for ratio, watch in [(0.1, 1.0), (0.2, 0.8), (0.3, 0.6), (0.5, 0.4)]:
        learning_db.upsert_retention_point(conn, "v1", "2026-12-16", ratio, ratio * 100, watch, 1)
    assert experiments.latest_metric(conn, "v1", "first_30s_retention") == pytest.approx(0.8)
    conn.close()


def test_mcq_answer_alignment_tripwire_catches_option_mapping_defect():
    script = {"beats": [
        {"id": "q01-answer", "overlay": {"kind": "qanswer",
            "question": "Why is a title block included?|A. It organizes and identifies important drawing details|B. It makes the paper heavier|C. It replaces all measurements|D. It hides mistakes",
            "lines": ["B. It makes the paper heavier"]}},
        {"id": "q01-why", "narration": "A title block identifies details such as the drawing name, scale, date and designer.",
         "overlay": {"lines": ["A title block identifies details such as the drawing name, scale, date and designer."]}},
    ]}
    qa_gate.FAILURES.clear(); qa_gate.WARNINGS.clear()
    qa_gate.check_mcq_answer_alignment(script)
    assert any("q01-answer" in item for item in qa_gate.FAILURES)

    fixed = {"beats": [
        {"id": "q01-answer", "overlay": {"kind": "qanswer",
            "question": "Why is a title block included?|A. It makes the paper heavier|B. It organizes and identifies important drawing details|C. It replaces all measurements|D. It hides mistakes",
            "lines": ["B. It organizes and identifies important drawing details"]}},
        {"id": "q01-why", "narration": "A title block identifies details such as the drawing name, scale, date and designer.",
         "overlay": {"lines": ["A title block identifies details such as the drawing name, scale, date and designer."]}},
    ]}
    qa_gate.FAILURES.clear(); qa_gate.WARNINGS.clear()
    qa_gate.check_mcq_answer_alignment(fixed)
    assert not qa_gate.FAILURES



def test_auto_assign_video_matches_active_experiment_group(tmp_path):
    conn = learning_db.connect(tmp_path / "learning.sqlite")
    eid = experiments.create(
        conn, "Prediction hooks improve openings", "hook_style",
        {"hook": "score-challenge-orientation"}, {"hook": "question-first-prediction-pause"},
        "first_30s_retention",
    )
    assignments = experiments.auto_assign_video(conn, "video1", {"hook_style": "question-first-prediction-pause"})
    assert assignments == [{"experiment_id": eid, "variable": "hook_style", "group": "experimental", "matched_value": "question-first-prediction-pause"}]
    groups = json.loads(conn.execute("SELECT videos_json FROM experiments WHERE experiment_id=?", (eid,)).fetchone()["videos_json"])
    assert groups["experimental"] == ["video1"]
    assert groups["control"] == []

    # Older productions used the descriptive label `prediction-first-active-recall`.
    # It is the same experimental hook configuration and must still be assigned.
    assignments = experiments.auto_assign_video(conn, "video2", {"hook_style": "prediction-first-active-recall"})
    assert assignments and assignments[0]["group"] == "experimental"
    groups = json.loads(conn.execute("SELECT videos_json FROM experiments WHERE experiment_id=?", (eid,)).fetchone()["videos_json"])
    assert groups["experimental"] == ["video1", "video2"]
    conn.close()
