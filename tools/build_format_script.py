#!/usr/bin/env python3
"""Build a creative-engine scene script from a topic record + verified curriculum content.

Usage:
  python3 tools/build_format_script.py content/topic-records/percentages-g6.json content/curriculum/percentages-g6.json data/percentages-production/scenes-script.json
"""
import argparse
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.creative import build_script, load_curriculum, load_topic_record, write_script  # noqa: E402
from revision_engine.direction_agent import direct, summarize, write_direction  # noqa: E402
from revision_engine.scene_director import plan_layout, select_cast  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("topic_record")
    ap.add_argument("curriculum")
    ap.add_argument("out", nargs="?", default="data/format-production/scenes-script.json")
    ap.add_argument("--layout", default=None, help="force a layout (see scene_director library); default: topic-seeded rotation")
    ap.add_argument("--avoid", nargs="*", default=[], help="layouts of recent productions to avoid repeating")
    ap.add_argument("--teacher", default=None, help="cast override: teacher character id")
    ap.add_argument("--learner", default=None, help="cast override: learner character id")
    ap.add_argument("--solution-style", default=None, choices=["cards", "sketch"], help="solution presentation override")
    ap.add_argument("--force", action="store_true", help="explicit human override of the policy gate (violations still recorded)")
    args = ap.parse_args()
    record = load_topic_record(Path(args.topic_record))
    content = load_curriculum(Path(args.curriculum))

    # --- policy gate: YouTube inauthentic-content rules shape the production ------
    # constraints from upload history auto-extend the avoid list; if the director's
    # seeded choice still violates (same cast pair, same layout as recent uploads),
    # iterate layouts — reseeding layout reseeds the cast — until the video is
    # materially different from recent ones. this is the policy deciding how the
    # video gets made, not a rubber stamp afterwards.
    sys.path.insert(0, str(Path(__file__).parent))
    from policy_agent import check_production, compute_constraints

    constraints = compute_constraints()
    avoid = list(args.avoid or [])
    if not args.layout:
        for al in constraints["avoid_layouts"]:
            if al not in avoid:
                avoid.append(al)

    def build_with_layout(layout_override=None):
        plan = plan_layout(record, content, layout_override=layout_override or args.layout, avoid=avoid or None)
        if args.teacher or args.learner:
            cast = select_cast(record, seed_layout=plan.layout)
            if args.teacher:
                cast["teacher"] = args.teacher
            if args.learner:
                cast["learner"] = args.learner
            plan.extra["cast"] = cast
        if args.solution_style:
            plan.extra["solution_style"] = args.solution_style
        return build_script(record, content, plan), plan

    script, plan = build_with_layout()
    report = check_production(script)
    if report["verdict"] == "FAIL" and not args.layout:
        from revision_engine.scene_director import LAYOUTS
        for alt in LAYOUTS:
            if alt == plan.layout or alt in avoid:
                continue
            try:
                alt_script, alt_plan = build_with_layout(alt)
            except Exception:
                continue
            alt_report = check_production(alt_script)
            if alt_report["verdict"] != "FAIL":
                print(f"policy gate: layout '{plan.layout}' failed ({report['findings'][0]['message'][:80]}) — reshaped to '{alt}'")
                script, plan, report = alt_script, alt_plan, alt_report
                break
    report["constraints_applied"] = constraints
    write_script(script, Path(args.out))
    policy_path = Path(args.out).parent / "policy-report.json"
    policy_path.write_text(json.dumps(report, indent=2))
    print(f"policy gate: {report['verdict']}" + ("" if not report["findings"] else " — " + "; ".join(f"{f['severity']}: {f['message'][:70]}" for f in report["findings"])))
    if report["verdict"] == "FAIL":
        if args.layout or args.teacher or args.learner or args.force:
            print("policy gate: FAIL overridden by user-forced inputs — violation recorded in policy-report.json", file=sys.stderr)
        else:
            print("POLICY GATE FAIL — production stopped before render. vary the inputs or review tools/policy_agent.py", file=sys.stderr)
            sys.exit(1)
    # pre-render creative direction — the animation director's brief
    brief = direct(record, content, script)
    direction_path = Path(args.out).parent / "direction.json"
    write_direction(brief, direction_path)
    print(summarize(brief))
    print(f"wrote {args.out}: {len(script['scenes'])} scenes, format={script['meta']['format']}, layout={plan.layout}")
    print(f"director rationale: {plan.rationale}")


if __name__ == "__main__":
    main()
