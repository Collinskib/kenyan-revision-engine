"""Serially produce missing question videos with retries (avoids TTS throttling)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.agents.orchestrator import produce  # noqa: E402
from revision_engine.cli import load_config, load_answers  # noqa: E402


def main():
    missing = sys.argv[1:] or ["q008", "q011", "q012", "q014", "q016", "q019"]
    cfg = load_config()
    answers = load_answers(cfg["paper_id"])
    results = {}
    for qid in missing:
        for attempt in (1, 2, 3):
            try:
                crop = ROOT / "data" / "question_crops" / f"{qid}-part1.png"
                report = produce(qid, answers["questions"][qid], crop, cfg, ROOT)
                results[qid] = {"verdict": report["verdict"], "duration": report["video"]["duration"]}
                print(f"{qid}: OK ({report['video']['duration']:.0f}s)", flush=True)
                break
            except Exception as exc:  # noqa: BLE001
                print(f"{qid}: attempt {attempt} failed: {str(exc)[:150]}", flush=True)
                time.sleep(20)
        else:
            results[qid] = {"error": "all attempts failed"}
    Path("/tmp/retry-summary.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
