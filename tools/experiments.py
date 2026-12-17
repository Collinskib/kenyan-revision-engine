"""Controlled experiment registry and evaluation.

Experiments compare groups of naturally published comparable videos. This tool
never auto-adopts changes; it returns evidence-backed recommendations only.
"""
import argparse
import json
import uuid
from datetime import datetime

import learning_db


def now():
    return datetime.now().isoformat(timespec="seconds")


def create(conn, hypothesis, variable, control_config, experimental_config, primary_metric,
           secondary_metrics=None, experiment_id=None):
    experiment_id = experiment_id or "exp-" + uuid.uuid4().hex[:8]
    ts = now()
    conn.execute("""
      INSERT OR REPLACE INTO experiments
      (experiment_id,hypothesis,variable,control_config_json,experimental_config_json,videos_json,
       primary_metric,secondary_metrics_json,confidence,decision,created_at,updated_at)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, (experiment_id, hypothesis, variable, json.dumps(control_config, sort_keys=True),
          json.dumps(experimental_config, sort_keys=True), json.dumps({"control": [], "experimental": []}),
          primary_metric, json.dumps(secondary_metrics or []), None, "in-progress", ts, ts))
    conn.commit()
    return experiment_id


def assign_videos(conn, experiment_id, control_videos, experimental_videos):
    row = conn.execute("SELECT videos_json FROM experiments WHERE experiment_id=?", (experiment_id,)).fetchone()
    if not row:
        raise KeyError(f"unknown experiment {experiment_id}")
    conn.execute("UPDATE experiments SET videos_json=?, updated_at=? WHERE experiment_id=?",
                 (json.dumps({"control": list(control_videos), "experimental": list(experimental_videos)}), now(), experiment_id))
    conn.commit()


def latest_metric(conn, video_id, metric):
    if metric == "first_30s_retention":
        # Derived metric: mean absolute audience watch ratio over the part of the
        # retention curve corresponding to the first 30 seconds of playback.
        vid = conn.execute("SELECT duration_s FROM videos WHERE video_id=?", (video_id,)).fetchone()
        duration = vid["duration_s"] if vid and vid["duration_s"] else None
        if not duration:
            return None
        cutoff = min(1.0, 30.0 / duration)
        row = conn.execute("""
          SELECT AVG(audience_watch_ratio) AS value FROM retention_segments
          WHERE video_id=? AND elapsed_ratio<=? AND snapshot_date=(SELECT MAX(snapshot_date) FROM retention_segments WHERE video_id=?)
        """, (video_id, cutoff, video_id)).fetchone()
        return row["value"] if row and row["value"] is not None else None
    row = conn.execute("""
      SELECT metrics_json FROM performance_snapshots WHERE video_id=? ORDER BY id DESC LIMIT 1
    """, (video_id,)).fetchone()
    if not row:
        return None
    val = json.loads(row["metrics_json"]).get(metric)
    return val if isinstance(val, (int, float)) else None


def group_values(conn, video_ids, metric):
    vals = []
    missing = []
    for vid in video_ids:
        v = latest_metric(conn, vid, metric)
        (vals.append((vid, v)) if v is not None else missing.append(vid))
    return vals, missing


def evaluate(conn, experiment_id, min_videos_per_group=2, adoption_threshold=0.05):
    row = conn.execute("SELECT * FROM experiments WHERE experiment_id=?", (experiment_id,)).fetchone()
    if not row:
        raise KeyError(f"unknown experiment {experiment_id}")
    exp = dict(row)
    groups = json.loads(exp.get("videos_json") or "{}")
    primary = exp.get("primary_metric")
    control_vals, control_missing = group_values(conn, groups.get("control", []), primary)
    experimental_vals, experimental_missing = group_values(conn, groups.get("experimental", []), primary)

    result = {
        "primary_metric": primary,
        "control": {"n": len(control_vals), "values": control_vals, "missing": control_missing},
        "experimental": {"n": len(experimental_vals), "values": experimental_vals, "missing": experimental_missing},
    }
    if len(control_vals) < min_videos_per_group or len(experimental_vals) < min_videos_per_group:
        result["decision"] = "inconclusive-insufficient-evidence"
        result["confidence"] = "low"
    else:
        cmean = sum(v for _, v in control_vals) / len(control_vals)
        emean = sum(v for _, v in experimental_vals) / len(experimental_vals)
        lift = (emean - cmean) / cmean if cmean else 0
        result.update({
            "control_mean": cmean,
            "experimental_mean": emean,
            "relative_lift": lift,
            "confidence": "medium" if len(control_vals) >= 3 and len(experimental_vals) >= 3 else "low",
        })
        result["decision"] = "recommend-adoption-test" if lift >= adoption_threshold else "inconclusive-or-negative"
    # A snapshot can be inconclusive because evidence has not matured without
    # ending the experiment. Keep insufficient-evidence experiments active while
    # preserving the evaluation outcome in results_json.
    stored_decision = "in-progress" if result["decision"] == "inconclusive-insufficient-evidence" else result["decision"]
    conn.execute("UPDATE experiments SET results_json=?, confidence=?, decision=?, updated_at=? WHERE experiment_id=?",
                 (json.dumps(result, sort_keys=True), result.get("confidence"), stored_decision, now(), experiment_id))
    conn.commit()
    return result


def supersede(conn, experiment_id, reason, replacement_id=None):
    """Close an obsolete experiment without calling it rejected or validated.

    Supersession preserves history while removing the experiment from active
    assignment/evaluation. It is the correct lifecycle state when a better
    controlled design replaces an immature duplicate before evidence accrues.
    """
    row = conn.execute("SELECT results_json,decision FROM experiments WHERE experiment_id=?", (experiment_id,)).fetchone()
    if not row:
        raise KeyError(f"unknown experiment {experiment_id}")
    if row["decision"] not in (None, "in-progress"):
        return {"experiment_id": experiment_id, "decision": row["decision"], "unchanged": True}
    results = json.loads(row["results_json"] or "{}")
    results["lifecycle_note"] = reason
    if replacement_id:
        results["replacement_experiment_id"] = replacement_id
    conn.execute("UPDATE experiments SET results_json=?, confidence=?, decision='superseded', updated_at=? WHERE experiment_id=?",
                 (json.dumps(results, sort_keys=True), "not-applicable", now(), experiment_id))
    conn.commit()
    return {"experiment_id": experiment_id, "decision": "superseded", "replacement": replacement_id}


def _norm(value):
    return str(value or "").strip().lower().replace("_", "-").replace(" ", "-")


# Controlled experiments must use stable configuration labels. These aliases keep
# older descriptive production labels comparable without weakening the rule that
# new productions should copy the exact experiment configuration from the brief.
_HOOK_ALIASES = {
    "question-first-prediction-pause": {
        "question-first-prediction-pause",
        "prediction-first-active-recall",
        "prediction-first-prediction-pause",
        "active-recall-prediction-pause",
    },
    "score-challenge-orientation": {
        "score-challenge-orientation",
        "score-challenge",
    },
}


def canonical_config_value(variable, value):
    norm = _norm(value)
    if variable == "hook_style":
        for canonical, aliases in _HOOK_ALIASES.items():
            if norm in aliases:
                return canonical
    return norm


def _config_values(config):
    if isinstance(config, dict):
        return [_norm(v) for v in config.values()]
    return [_norm(config)]


def auto_assign_video(conn, video_id, production_config):
    """Assign a produced video to matching active experiment groups.

    Matching is deliberately conservative but tolerant of small key naming
    differences (for example control config {'hook': 'score-challenge'} versus
    production config {'hook_style': 'score-challenge'}). A video can be in only
    one group per experiment; existing assignments are not duplicated.
    Returns a list of assignment records for the manifest.
    """
    assignments = []
    rows = conn.execute("""
      SELECT experiment_id,variable,control_config_json,experimental_config_json,videos_json
      FROM experiments WHERE decision IS NULL OR decision='in-progress'
    """).fetchall()
    for row in rows:
        variable = row["variable"]
        production_value = production_config.get(variable)
        if production_value is None and variable == "hook_style":
            production_value = production_config.get("hook")
        if production_value is None:
            continue
        prod_norm = canonical_config_value(variable, production_value)
        control_values = [canonical_config_value(variable, v) for v in _config_values(json.loads(row["control_config_json"] or "{}"))]
        experimental_values = [canonical_config_value(variable, v) for v in _config_values(json.loads(row["experimental_config_json"] or "{}"))]
        def matches(values):
            return any(
                prod_norm == v or
                (len(prod_norm) >= 5 and len(v) >= 5 and (prod_norm in v or v in prod_norm))
                for v in values
            )
        group = "experimental" if matches(experimental_values) else "control" if matches(control_values) else None
        if not group:
            continue
        groups = json.loads(row["videos_json"] or "{}")
        groups.setdefault("control", [])
        groups.setdefault("experimental", [])
        for other in ("control", "experimental"):
            if video_id in groups[other] and other != group:
                groups[other].remove(video_id)
        if video_id not in groups[group]:
            groups[group].append(video_id)
        conn.execute("UPDATE experiments SET videos_json=?, updated_at=? WHERE experiment_id=?",
                     (json.dumps(groups), now(), row["experiment_id"]))
        assignments.append({"experiment_id": row["experiment_id"], "variable": variable,
                            "group": group, "matched_value": production_value})
    return assignments


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("hypothesis"); c.add_argument("variable"); c.add_argument("primary_metric")
    c.add_argument("--control", default="{}"); c.add_argument("--experimental", default="{}")
    c.add_argument("--secondary", default="")
    a = sub.add_parser("assign")
    a.add_argument("experiment_id"); a.add_argument("--control-videos", required=True); a.add_argument("--experimental-videos", required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("experiment_id")
    x = sub.add_parser("supersede")
    x.add_argument("experiment_id"); x.add_argument("--reason", required=True); x.add_argument("--replacement")
    for p in (c, a, e, x):
        p.add_argument("--db")
    args = ap.parse_args()
    conn = learning_db.connect(args.db)
    if args.cmd == "create":
        eid = create(conn, args.hypothesis, args.variable, json.loads(args.control), json.loads(args.experimental),
                     args.primary_metric, [x.strip() for x in args.secondary.split(",") if x.strip()])
        print(eid)
    elif args.cmd == "assign":
        assign_videos(conn, args.experiment_id,
                      [x for x in args.control_videos.split(",") if x],
                      [x for x in args.experimental_videos.split(",") if x])
        print("assigned")
    elif args.cmd == "supersede":
        print(json.dumps(supersede(conn, args.experiment_id, args.reason, args.replacement), indent=2))
    else:
        print(json.dumps(evaluate(conn, args.experiment_id), indent=2))
    conn.close()


if __name__ == "__main__":
    main()
