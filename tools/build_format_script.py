#!/usr/bin/env python3
"""Build a creative-engine scene script from a topic record + verified curriculum content.

Usage:
  python3 tools/build_format_script.py content/topic-records/percentages-g6.json content/curriculum/percentages-g6.json data/percentages-production/scenes-script.json
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.creative import build_script, load_curriculum, load_topic_record, write_script  # noqa: E402


def main() -> None:
    record_path = Path(sys.argv[1])
    curriculum_path = Path(sys.argv[2])
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("data/format-production/scenes-script.json")
    record = load_topic_record(record_path)
    content = load_curriculum(curriculum_path)
    script = build_script(record, content)
    write_script(script, out_path)
    print(f"wrote {out_path}: {len(script['scenes'])} scenes, format={script['meta']['format']}")


if __name__ == "__main__":
    main()
