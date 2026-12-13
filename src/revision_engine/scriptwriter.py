from __future__ import annotations


def build_script(question_id: str, answer: dict) -> list[dict]:
    options = "\n".join(f"{letter}. {text}" for letter, text in answer["options"].items())
    steps = "\n".join(f"{idx}. {step}" for idx, step in enumerate(answer["steps"], start=1))
    correct_letter = answer["correct_answer"]
    notes = answer.get("wrong_option_notes", {})
    wrong = []
    for letter, text in answer["options"].items():
        if letter != correct_letter:
            wrong.append(notes.get(letter, f"{letter} is not the best choice: {text}."))
    return [
        {
            "id": "hook",
            "kind": "hook",
            "title": "Grade 7 Agriculture Revision",
            "text": "This question looks simple, but it can trip you faster than loose soil in heavy rain. Let us break it down the smart way.",
        },
        {
            "id": "question",
            "kind": "question",
            "title": "Read the complete question",
            "text": f"Question one. {answer['question']}\n{options}",
        },
        {
            "id": "attempt",
            "kind": "question",
            "title": "Pause and attempt it",
            "text": "Pause the video now. Look at the four options carefully, choose your answer, then continue when you are ready.",
        },
        {
            "id": "steps",
            "kind": "steps",
            "title": "Step-by-step reasoning",
            "text": steps,
        },
        {
            "id": "explain",
            "kind": "explain",
            "title": "Understand the idea",
            "text": answer["explanation"],
        },
        {
            "id": "eliminate",
            "kind": "eliminate",
            "title": "Eliminate the wrong options",
            "text": "\n".join(wrong),
        },
        {
            "id": "answer",
            "kind": "answer",
            "title": "Correct answer",
            "text": f"The correct answer is {correct_letter}: {answer['answer_text']}.",
        },
        {
            "id": "tip",
            "kind": "tip",
            "title": "Exam tip",
            "text": answer["exam_tip"],
        },
        {
            "id": "recap",
            "kind": "recap",
            "title": "Quick recap",
            "text": f"Remember this like a chorus: too much chemical fertilizer can pollute the soil. The answer is {correct_letter}. In the next question, we use the same smart elimination method.",
        },
    ]
