import json
from pathlib import Path


def test_answer_key_schema():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "tests/fixtures/synthetic_answer_key.json").read_text())
    q1 = data["questions"]["q001"]
    assert q1["correct_answer"] in q1["options"]
    assert q1["answer_text"] == q1["options"][q1["correct_answer"]]
    assert len(q1["steps"]) >= 3
