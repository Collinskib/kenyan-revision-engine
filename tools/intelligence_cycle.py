"""Run the recurring competitive-intelligence learning cycle.

Default behavior is deliberately conservative: refresh monitored channels,
re-evaluate evidence, review active experiments and produce reports/briefs. It
never auto-creates or auto-adopts experiments unless separately instructed by a
human/agent decision.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import innovation_evaluator
import intelligence_store
import learning_analyst
import learning_db
import production_brief

ROOT = Path(__file__).resolve().parent.parent


def run_step(cmd, logdir, name):
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
    logdir.mkdir(parents=True, exist_ok=True)
    (logdir / f"{name}.log").write_text(proc.stdout + ("\nSTDERR:\n" + proc.stderr if proc.stderr else ""))
    return {"command": cmd, "returncode": proc.returncode,
            "stdout_excerpt": proc.stdout[-1000:], "stderr_excerpt": proc.stderr[-500:]}


def experiment_retention_targets(db_path=None):
    """Videos whose retention curves are needed for active controlled experiments."""
    conn = learning_db.connect(db_path)
    targets = []
    for row in conn.execute("SELECT videos_json FROM experiments WHERE decision IS NULL OR decision='in-progress'"):
        try:
            groups = json.loads(row["videos_json"] or "{}")
        except Exception:
            groups = {}
        for group in ["control", "experimental"]:
            for vid in groups.get(group) or []:
                if vid and vid not in targets:
                    targets.append(vid)
    conn.close()
    return targets


def cycle(db_path=None, max_videos=8, transcripts=True, comments=False, analytics=True):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    logdir = intelligence_store.INTEL_ROOT / "reports" / f"cycle-{stamp}"
    results = {}
    if analytics:
        analytics_cmd = [sys.executable, str(ROOT / "tools/analytics_report.py")]
        targets = experiment_retention_targets(db_path)
        if targets:
            analytics_cmd += ["--retention-video", ",".join(targets)]
        if db_path:
            analytics_cmd += ["--db", str(db_path)]
        results["analytics"] = run_step(analytics_cmd, logdir, "analytics")
        # Analytics failure must not erase or block competitor/evaluation state;
        # record it and continue with the evidence already in the database.
    refresh_cmd = [sys.executable, str(ROOT / "tools/competitive_intelligence.py"), "refresh", "--max-videos", str(max_videos)]
    if transcripts:
        refresh_cmd.append("--transcripts")
    if comments:
        refresh_cmd.append("--comments")
    if db_path:
        refresh_cmd += ["--db", str(db_path)]
    results["refresh"] = run_step(refresh_cmd, logdir, "refresh")
    if results["refresh"]["returncode"] != 0:
        return {"status": "refresh-failed", "results": results, "logdir": str(logdir)}

    evaluation = innovation_evaluator.evaluate(db_path)
    results["evaluation"] = {"ideas": len(evaluation["ideas"]), "export": evaluation["export"]}
    review = learning_analyst.review_experiments(db_path)
    results["experiment_review"] = review

    report_cmd = [sys.executable, str(ROOT / "tools/competitive_intelligence.py"), "report"]
    if db_path:
        report_cmd += ["--db", str(db_path)]
    results["report"] = run_step(report_cmd, logdir, "report")

    briefs = {}
    for video_type in ["longform", "short"]:
        brief, jp, mp = production_brief.write_brief(video_type, f"next-{video_type}", db_path)
        briefs[video_type] = {"json": str(jp), "markdown": str(mp),
                              "selected_experiment": (brief.get("selected_controlled_experiment") or {}).get("idea_id")}
    results["production_briefs"] = briefs
    out = {"status": "ok", "completed_at": datetime.now().isoformat(timespec="seconds"),
           "results": results, "logdir": str(logdir)}
    intelligence_store.dump_json(logdir / "cycle-result.json", out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--max-videos", type=int, default=8)
    ap.add_argument("--no-transcripts", action="store_true")
    ap.add_argument("--comments", action="store_true")
    ap.add_argument("--no-analytics", action="store_true")
    args = ap.parse_args()
    print(json.dumps(cycle(args.db, args.max_videos, not args.no_transcripts, args.comments, not args.no_analytics), indent=2)[:8000])


if __name__ == "__main__":
    main()
