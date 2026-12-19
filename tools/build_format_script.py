#!/usr/bin/env python3
"""Build a creative-engine scene script from a topic record + verified curriculum content.

Usage:
  python3 tools/build_format_script.py content/topic-records/percentages-g6.json content/curriculum/percentages-g6.json data/percentages-production/scenes-script.json
"""
import argparse
import sys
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
    args = ap.parse_args()
    record = load_topic_record(Path(args.topic_record))
    content = load_curriculum(Path(args.curriculum))
    plan = plan_layout(record, content, layout_override=args.layout, avoid=args.avoid or None)
    if args.teacher or args.learner:
        cast = select_cast(record, seed_layout=plan.layout)
        if args.teacher:
            cast["teacher"] = args.teacher
        if args.learner:
            cast["learner"] = args.learner
        plan.extra["cast"] = cast
    if args.solution_style:
        plan.extra["solution_style"] = args.solution_style
    script = build_script(record, content, plan)
    write_script(script, Path(args.out))
    # pre-render creative direction — the animation director's brief
    brief = direct(record, content, script)
    direction_path = Path(args.out).parent / "direction.json"
    write_direction(brief, direction_path)
    print(summarize(brief))
    print(f"wrote {args.out}: {len(script['scenes'])} scenes, format={script['meta']['format']}, layout={plan.layout}")
    print(f"director rationale: {plan.rationale}")


if __name__ == "__main__":
    main()
