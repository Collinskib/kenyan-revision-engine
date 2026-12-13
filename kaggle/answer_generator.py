"""
Free-GPU Kaggle worker for drafting structured answers with an open-source model.

Expected input JSON:
{
  "paper_id": "...",
  "subject": "Agriculture",
  "grade": "Grade 7",
  "questions": [
    {"question_id": "q001", "question_number": 1, "text": "...", "marks": 1}
  ]
}

Example Kaggle setup cell:
  !pip install -q transformers==4.47.1 accelerate==1.2.1 bitsandbytes==0.45.0
  !python answer_generator.py --input questions_payload.json --output answer_drafts.json

The output is a draft only. It must pass local verification and human review before publishing.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MODEL = "Qwen/Qwen2.5-3B-Instruct"

PROMPT_TEMPLATE = """You are an experienced Kenyan Grade 7 Agriculture revision teacher.
Answer the examination question using simple, accurate, learner-friendly language.
Use Kenyan classroom examples where helpful, but never change the examination wording.
Teach the underlying concept, not just a generic multiple-choice trick.
Keep explanations concise, question-specific and suitable for a 60-120 second video.
Avoid forced slang, exaggerated enthusiasm and repetitive motivational phrases.
Explain the mechanism: what happens, why it happens, and why the correct option is best.
Break the explanation into two or three short progressive teaching moments when possible, each with a concise visual display phrase.
For multiple-choice questions, make wrong-option elimination nuanced: explain when each wrong option could be useful, then why it is not the intended answer.
When all wrong options fail for the same underlying reason, write ONE combined elimination beat covering all of them (field elimination_combined) instead of separate per-letter steps - stretched elimination is a boredom risk. Keep it under 30 words.
Never refer to an option by its bare letter alone in narration (steps, elimination, recap): learners will not remember what each letter was. Always restate the option content first, e.g. 'Option C, use of excessive chemical fertilizers, is different because...'. For grouped references, restate the contents, e.g. 'Organic manure, compost pits and kitchen leftovers, options A, B and D, can be useful when managed properly.'
Return only valid JSON with these keys:
question_understood, proposed_answer, explanation, explanation_moments, step_by_step_reasoning,
step_display, elimination_steps, elimination_key, why_answer_is_correct, exam_tip, tip_keywords,
recap_bullets, uncertainties, verification_status, confidence.
If the question is ambiguous or incomplete, say so in uncertainties and lower confidence.

Grade: {grade}
Subject: {subject}
Question number: {number}
Question text:
{text}
"""


def extract_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        raise ValueError("model did not return a JSON object")
    return json.loads(match.group(0))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-new-tokens", type=int, default=700)
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        device_map="auto" if torch.cuda.is_available() else None,
    )

    results = []
    for question in payload["questions"]:
        prompt = PROMPT_TEMPLATE.format(
            grade=payload.get("grade", "Grade 7"),
            subject=payload.get("subject", "Agriculture"),
            number=question.get("question_number"),
            text=question.get("text") or question.get("text_start") or "",
        )
        messages = [
            {"role": "system", "content": "You produce accurate structured JSON for school revision. You never invent facts."},
            {"role": "user", "content": prompt},
        ]
        model_input = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, return_tensors="pt").to(model.device)
        generated = model.generate(model_input, max_new_tokens=args.max_new_tokens, do_sample=False, temperature=None)
        output_text = tokenizer.decode(generated[0][model_input.shape[-1]:], skip_special_tokens=True)
        try:
            parsed = extract_json(output_text)
            status = "draft_generated"
        except Exception as exc:
            parsed = {"raw_model_output": output_text, "uncertainties": [str(exc)], "confidence": 0.0}
            status = "parse_failed"
        results.append({
            "question_id": question["question_id"],
            "question_number": question.get("question_number"),
            "status": status,
            "draft": parsed,
        })

    output = {
        "paper_id": payload.get("paper_id"),
        "model": args.model,
        "prompt_version": "kenyan-teacher-json-v4",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "requires_independent_verification": True,
        "results": results,
    }
    Path(args.output).write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({"output": args.output, "questions": len(results), "model": args.model}, indent=2))


if __name__ == "__main__":
    main()
