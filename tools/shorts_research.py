"""Research miner for Shorts topics and misconception candidates.

This deterministic agent mines verified local answer banks. It does not declare a
wrong option to be a proven common learner misconception; such candidates are
marked for educator review before use in the exam_mistake format.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def keywords(text):
    words = re.findall(r"[a-zA-Z][a-zA-Z-]{3,}", text.lower())
    stop = {"which", "following", "common", "what", "when", "where", "learner", "question", "these", "their", "they"}
    out = []
    for w in words:
        if w not in stop and w not in out:
            out.append(w)
    return out[:8]


def mine(answer_json):
    data = json.loads(Path(answer_json).read_text())
    rows = []
    for qid, q in sorted(data.get("questions", {}).items()):
        correct = q.get("correct_answer")
        wrongs = [{"letter": k, "text": v, "review_status": "candidate-only-requires-educator-review"}
                  for k, v in q.get("options", {}).items() if k != correct]
        rows.append({
            "question_id": qid,
            "question_number": q.get("question_number"),
            "topic_keywords": keywords(q.get("question", "") + " " + q.get("explanation", "")),
            "verified_correct_answer": q.get("answer_text"),
            "misconception_candidates": wrongs[:2],
            "usable_formats": ["exam_challenge", "visual_id", "concept_revision", "rapid_fire"] + (["exam_mistake"] if wrongs else []),
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("answers", nargs="?", default=str(ROOT / "data/answers/grade7-agriculture-end-t2-2026.json"))
    args = ap.parse_args()
    rows = mine(args.answers)
    out = ROOT / "data/shorts/research-candidates.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"source": args.answers, "candidates": rows}, indent=2))
    print(f"wrote {out}: {len(rows)} candidates")


if __name__ == "__main__":
    main()
