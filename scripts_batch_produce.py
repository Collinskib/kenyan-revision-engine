"""Batch-produce all Section A question videos in parallel."""
import json
import sys
import traceback
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.agents.orchestrator import produce  # noqa: E402
from revision_engine.cli import load_config, load_answers  # noqa: E402


def work(qid):
    try:
        cfg = load_config()
        answers = load_answers(cfg["paper_id"])
        answer = answers["questions"][qid]
        crop = ROOT / "data" / "question_crops" / f"{qid}-part1.png"
        report = produce(qid, answer, crop, cfg, ROOT)
        return qid, {"verdict": report["verdict"], "duration": report["video"]["duration"], "open": report["open_p0_p1_count"]}
    except Exception as exc:  # noqa: BLE001
        return qid, {"error": str(exc), "trace": traceback.format_exc()[-1500:]}


if __name__ == "__main__":
    qids = [f"q{i:03d}" for i in range(1, 21)]
    with Pool(4) as pool:
        results = pool.map(work, qids)
    summary = dict(results)
    Path("/tmp/batch-produce-summary.json").write_text(json.dumps(summary, indent=2))
    ok = sum(1 for r in summary.values() if "verdict" in r)
    print(json.dumps({"done": ok, "failed": 20 - ok}, indent=2))
