"""Produce a batch of non-duplicate Shorts across the approved formats."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ["exam_challenge", "visual_id", "concept_revision", "exam_mistake", "rapid_fire"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ROOT / "data/answers/grade7-agriculture-end-t2-2026.json"))
    ap.add_argument("--formats", default=",".join(FORMATS))
    ap.add_argument("--qa", action="store_true", help="run QA after each successful production")
    args = ap.parse_args()
    results = []
    for fmt in [x.strip() for x in args.formats.split(",") if x.strip()]:
        cmd = [str(ROOT / ".venv/bin/python"), str(ROOT / "tools/produce_short.py"), "--answers", args.answers, "--format", fmt]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        item = {"format": fmt, "production_rc": p.returncode}
        if p.returncode == 0:
            item["production"] = json.loads(p.stdout[p.stdout.index("{"):])
            if args.qa:
                q = subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "tools/shorts_qa.py"), item["production"]["manifest"]],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                item["qa_rc"] = q.returncode
                try:
                    item["qa"] = json.loads(q.stdout[q.stdout.index("{"):])
                except Exception:
                    item["qa_error"] = (q.stdout + q.stderr)[-1000:]
        else:
            item["error"] = (p.stdout + p.stderr)[-1200:]
        results.append(item)
    out = ROOT / "data/shorts/batch-report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"results": results}, indent=2))
    print(json.dumps({"results": results, "report": str(out)}, indent=2))
    raise SystemExit(0 if all(r.get("production_rc") == 0 and (not args.qa or r.get("qa_rc") == 0) for r in results) else 1)


if __name__ == "__main__":
    main()
