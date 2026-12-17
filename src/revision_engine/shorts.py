"""Dedicated vertical YouTube Shorts production pipeline.

This is not a crop of the long-form renderer. It builds short-form scripts,
vertical layouts, measured narration, captions, manifests and registry records
for mobile-first educational Shorts.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import textwrap
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from revision_engine.tts import synthesize_sections
from revision_engine.video import audio_duration, run

W, H = 1080, 1920
FPS = 30
NAVY = "#071626"
NAVY2 = "#0D2B45"
GREEN = "#35D399"
AMBER = "#FFC857"
WHITE = "#F8FAFC"
MUTED = "#A9C0D4"
RED = "#FF6B6B"
BLUE = "#58A6FF"
FONT_DISPLAY = "assets/fonts/Anton-Regular.ttf"
FONT_BODY = "assets/fonts/Oswald-Bold.ttf"
FALLBACK_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
VOICE = "en-KE-ChilembaNeural"
FALLBACK_VOICE = "en-KE-AsiliaNeural"
SHORTS_VERSION = "shorts-v1-vertical-2026-12-16"

FORMAT_NAMES = {
    "exam_challenge": "Single-question examination challenge",
    "visual_id": "Visual identification challenge",
    "concept_revision": "One-minute concept revision",
    "exam_mistake": "Common examination mistake",
    "rapid_fire": "Three-question rapid-fire challenge",
}


def font(size: int, display: bool = False):
    path = Path(FONT_DISPLAY if display else FONT_BODY)
    if not path.exists():
        path = Path(FALLBACK_FONT)
    return ImageFont.truetype(str(path), size)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def load_answer_bank(path: Path) -> tuple[dict, list[dict]]:
    data = json.loads(path.read_text())
    questions = []
    for qid, q in data["questions"].items():
        q = dict(q)
        q["question_id"] = qid
        questions.append(q)
    return data.get("paper", {}), questions


def load_calendar(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text())
    return {"items": [], "covered": {}}


def save_calendar(path: Path, cal: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cal, indent=2, sort_keys=True))


def content_key(format_name: str, question_ids: list[str]) -> str:
    return sha(format_name + "|" + ",".join(question_ids))


def select_question(questions: list[dict], format_name: str, calendar: dict) -> dict:
    # Avoid immediate reuse across formats too; otherwise a batch of five "different"
    # Shorts can silently become five versions of the same question.
    covered_map = calendar.get("covered", {})
    covered = {qid for ids in covered_map.values() for qid in ids}
    ordered = sorted(questions, key=lambda x: x.get("question_number", 999))
    if format_name == "rapid_fire":
        ordered = sorted(ordered, key=lambda x: len(x.get("question", "")))
    for q in ordered:
        if q["question_id"] not in covered and q.get("correct_answer") and q.get("options"):
            return q
    raise RuntimeError(f"no unused question available for {format_name}")


def concise(text: str, max_chars: int = 250) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    # Never create a visually plausible but grammatically broken explanation by
    # chopping a sentence in half. Prefer whole sentences; if the first sentence
    # alone is too long, keep slightly more text rather than corrupting the idea.
    sentence_end = max(text.rfind(". ", 0, max_chars), text.rfind("! ", 0, max_chars), text.rfind("? ", 0, max_chars))
    if sentence_end >= int(max_chars * 0.45):
        return text[:sentence_end + 1]
    return text


def build_script(format_name: str, question: dict, questions: list[dict] | None = None) -> dict:
    """Build one of the five approved short-form script formats."""
    answer = question.get("answer_text") or question.get("options", {}).get(question.get("correct_answer"), "")
    correct = question.get("correct_answer", "")
    explanation = concise(question.get("explanation") or " ".join(question.get("steps", [])), 320)
    topic = question.get("topic") or "revision"
    qtext = question["question"]
    explanation_parts = re.split(r"(?<=[.!?])\s+", explanation)
    concept_core = explanation_parts[0] if explanation_parts and explanation_parts[0] else explanation
    concept_rest = " ".join(explanation_parts[1:]) or f"Connect the idea to the correct answer: {answer}."

    if format_name == "exam_challenge":
        sections = [
            {"id": "hook", "kind": "hook", "text": f"One exam detail decides this question. Can you spot it?", "target": 4.5},
            {"id": "question", "kind": "question", "text": qtext + " " + " ".join(f"{k}. {v}." for k, v in question["options"].items()), "target": 13},
            {"id": "countdown", "kind": "countdown", "text": "Lock in your answer.", "target": 5},
            {"id": "answer", "kind": "answer", "text": f"The correct answer is {correct}: {answer}.", "target": 6},
            {"id": "explain", "kind": "explanation", "text": explanation, "target": 13},
            {"id": "takeaway", "kind": "takeaway", "text": "Key idea: " + concise(explanation, 120) + " Follow Excel with Tr Collo for tomorrow's challenge.", "target": 9},
        ]
    elif format_name == "visual_id":
        sections = [
            {"id": "hook", "kind": "hook", "text": "Look carefully. What examination concept is hiding in this scene?", "target": 5},
            {"id": "question", "kind": "question", "text": qtext + " " + " ".join(f"{k}. {v}." for k, v in question["options"].items()), "target": 12},
            {"id": "countdown", "kind": "countdown", "text": "Your five seconds start now.", "target": 5},
            {"id": "answer", "kind": "answer", "text": f"It is {correct}: {answer}.", "target": 5.5},
            {"id": "explain", "kind": "explanation", "text": explanation, "target": 14},
            {"id": "takeaway", "kind": "takeaway", "text": "Visual questions reward careful observation. Follow for the next identification challenge.", "target": 7},
        ]
    elif format_name == "concept_revision":
        sections = [
            {"id": "hook", "kind": "hook", "text": f"Revise this exam concept in under one minute.", "target": 4.5},
            {"id": "concept", "kind": "concept", "text": concept_core, "target": 10},
            {"id": "explain", "kind": "explanation", "text": concept_rest, "target": 16},
            {"id": "answer", "kind": "answer", "text": f"The key exam answer is {answer}.", "target": 6},
            {"id": "takeaway", "kind": "takeaway", "text": "Say the idea once more in your own words. That is how it sticks. Follow for daily revision.", "target": 9},
        ]
    elif format_name == "exam_mistake":
        wrong = next((k for k in question.get("options", {}) if k != correct), "A")
        wrong_text = question.get("options", {}).get(wrong, "")
        sections = [
            {"id": "hook", "kind": "hook", "text": "This question is easy to misread when revision is rushed.", "target": 5},
            {"id": "question", "kind": "question", "text": qtext, "target": 10},
            {"id": "mistake", "kind": "mistake", "text": f"A possible trap is {wrong}: {wrong_text}. Compare it with the verified idea: {concise(explanation, 110)}", "target": 11},
            {"id": "answer", "kind": "answer", "text": f"The correct answer is {correct}: {answer}.", "target": 6},
            {"id": "explain", "kind": "explanation", "text": explanation, "target": 13},
            {"id": "takeaway", "kind": "takeaway", "text": "In exams, watch for extreme words like excessive. Follow for more mistake alerts.", "target": 8},
        ]
    elif format_name == "rapid_fire":
        pool = [question] + [q for q in (questions or []) if q.get("question_id") != question.get("question_id")][:2]
        quiz = []
        answers = []
        for i, q in enumerate(pool[:3], 1):
            a = q.get("answer_text") or q.get("options", {}).get(q.get("correct_answer"), "")
            quiz.append(f"{i}. {q['question']}")
            answers.append(f"{i}. {a}")
        sections = [
            {"id": "hook", "kind": "hook", "text": "Three rapid-fire exam questions. How many can you get right?", "target": 5},
            {"id": "rapid-questions", "kind": "rapid", "text": " ".join(quiz), "target": 20},
            {"id": "countdown", "kind": "countdown", "text": "Lock in all three answers.", "target": 5},
            {"id": "rapid-answers", "kind": "rapid_answer", "text": " ".join(answers), "target": 15},
            {"id": "takeaway", "kind": "takeaway", "text": "Comment your score out of three, then follow for the next rapid round.", "target": 7},
        ]
    else:
        raise ValueError(f"unknown short format {format_name}")

    return {
        "format": format_name,
        "format_name": FORMAT_NAMES[format_name],
        "question_id": question.get("question_id"),
        "question_number": question.get("question_number"),
        "question": qtext,
        "options": question.get("options", {}),
        "correct_answer": correct,
        "answer_text": answer,
        "topic": topic,
        "sections": sections,
        "voice": VOICE,
        "version": SHORTS_VERSION,
    }


def wrap(draw, text: str, fnt, width: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for word in words:
        test = (cur + " " + word).strip()
        if draw.textbbox((0, 0), test, font=fnt)[2] <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_center(draw, y, text, fnt, fill=WHITE, width=920, spacing=10):
    lines = wrap(draw, text, fnt, width)
    for line in lines:
        box = draw.textbbox((0, 0), line, font=fnt)
        draw.text(((W - (box[2] - box[0])) / 2, y), line, font=fnt, fill=fill)
        y += (box[3] - box[1]) + spacing
    return y


def round_rect(draw, xy, fill, outline=None, radius=34, width=3):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def base_frame(title: str, chip: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), NAVY)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 16), fill=GREEN)
    draw.ellipse((820, -280, 1260, 180), fill=NAVY2)
    draw.ellipse((-240, 1550, 280, 2070), fill=NAVY2)
    draw.text((54, 60), "EXCEL WITH TR COLLO", font=font(34, True), fill=GREEN)
    chip_w = draw.textbbox((0, 0), chip, font=font(28, True))[2] + 44
    round_rect(draw, (W - chip_w - 52, 54, W - 52, 112), fill=NAVY2, outline=GREEN, radius=28, width=2)
    draw.text((W - chip_w - 30, 69), chip, font=font(28, True), fill=WHITE)
    draw.text((54, 1780), title.upper(), font=font(28, True), fill=MUTED)
    return img, draw


def draw_soil_diagram(draw, box):
    x1, y1, x2, y2 = box
    round_rect(draw, box, fill="#10263A", outline=BLUE, radius=30, width=3)
    draw.rectangle((x1 + 35, y1 + 210, x2 - 35, y2 - 35), fill="#6B3F22")
    draw.rectangle((x1 + 35, y1 + 210, x2 - 35, y1 + 270), fill="#3E7C43")
    # plants
    for x in range(x1 + 100, x2 - 60, 150):
        draw.line((x, y1 + 220, x, y1 + 120), fill=GREEN, width=8)
        draw.ellipse((x - 38, y1 + 115, x, y1 + 155), fill=GREEN)
        draw.ellipse((x, y1 + 100, x + 42, y1 + 145), fill=GREEN)
    # fertilizer granules building up
    for i in range(30):
        px = x1 + 70 + (i * 73) % max(100, x2 - x1 - 140)
        py = y1 + 310 + (i * 41) % max(80, y2 - y1 - 390)
        draw.ellipse((px, py, px + 16, py + 16), fill=AMBER)
    draw.text((x1 + 55, y1 + 40), "EXCESS CHEMICAL BUILDUP", font=font(36, True), fill=AMBER)
    draw.text((x1 + 55, y2 - 95), "soil health drops", font=font(30), fill=WHITE)


def draw_neutral_exam_visual(draw, box):
    x1, y1, x2, y2 = box
    round_rect(draw, box, fill="#10263A", outline=BLUE, radius=30, width=3)
    draw.text((x1 + 55, y1 + 38), "EXAM CLUE CHECK", font=font(38, True), fill=AMBER)
    # paper card
    round_rect(draw, (x1 + 70, y1 + 105, x1 + 330, y2 - 55), fill="#F8FAFC", radius=18)
    for yy in range(y1 + 150, y2 - 90, 48):
        draw.line((x1 + 105, yy, x1 + 295, yy), fill="#668199", width=8)
    # magnifying glass
    cx, cy, r = x2 - 190, y1 + 190, 82
    draw.ellipse((cx-r, cy-r, cx+r, cy+r), outline=GREEN, width=16)
    draw.line((cx+55, cy+55, cx+150, cy+150), fill=GREEN, width=22)
    draw.text((x2 - 230, y2 - 92), "read the key words", font=font(29), fill=WHITE)


def soil_related(script):
    text = (script.get("question", "") + " " + script.get("answer_text", "")).lower()
    return any(word in text for word in ["soil", "fertilizer", "fertiliser", "compost", "manure"])


def render_frame(script: dict, section: dict, out_path: Path, countdown: int | None = None) -> Path:
    kind = section["kind"] if countdown is None else "countdown"
    chip = {"hook": "QUICK CHALLENGE", "question": "YOUR TURN", "countdown": "THINK", "answer": "ANSWER", "explanation": "WHY", "takeaway": "REMEMBER", "concept": "CONCEPT", "mistake": "MISTAKE ALERT", "rapid": "RAPID FIRE", "rapid_answer": "ANSWERS"}.get(kind, "REVISION")
    img, draw = base_frame(script["format_name"], chip)
    accent = GREEN if kind not in {"mistake"} else RED

    if kind == "hook":
        draw_center(draw, 360, "CAN YOU SCORE THIS?", font(82, True), AMBER, 930, 16)
        draw_center(draw, 710, section["text"], font(48), WHITE, 850, 14)
        round_rect(draw, (150, 1120, 930, 1265), fill=NAVY2, outline=accent, radius=40, width=4)
        draw_center(draw, 1165, "PAUSE  •  THINK  •  ANSWER", font(38, True), GREEN, 760)
    elif kind in {"question", "concept", "rapid"}:
        round_rect(draw, (70, 270, 1010, 1270), fill="#F8FAFC", outline=accent, radius=42, width=6)
        draw.text((115, 320), "QUESTION" if kind == "question" else chip, font=font(42, True), fill="#0A1F33")
        body = script["question"] if kind == "question" else section["text"]
        fnt = font(42 if len(body) < 260 else 34)
        y = 410
        for line in wrap(draw, body, fnt, 850):
            draw.text((115, y), line, font=fnt, fill="#0A1F33")
            y += 54 if len(body) < 260 else 44
        if kind == "question" and script.get("correct_answer"):
            opts = section["text"].split(" A. ")[-1]
            # Draw options from the structured source, not by reparsing narration.
            y = max(y + 25, 810)
            source_options = script.get("options") or {}
            for letter, opt in source_options.items():
                draw.text((125, y), f"{letter}.  {opt}", font=font(34), fill="#173B57")
                y += 66
        if kind == "question":
            if soil_related(script):
                draw_soil_diagram(draw, (110, 1320, 970, 1690))
            else:
                draw_neutral_exam_visual(draw, (110, 1320, 970, 1690))
    elif kind == "countdown":
        n = countdown if countdown is not None else 5
        draw_center(draw, 450, str(n), font(250, True), AMBER, 900)
        draw_center(draw, 900, "LOCK IN YOUR ANSWER", font(54, True), WHITE, 850)
        bar_w = int(780 * n / 5)
        round_rect(draw, (150, 1120, 930, 1190), fill=NAVY2, outline=MUTED, radius=35)
        if bar_w:
            round_rect(draw, (150, 1120, 150 + bar_w, 1190), fill=GREEN, radius=35)
    elif kind == "answer":
        draw_center(draw, 350, "ANSWER REVEAL", font(70, True), GREEN, 900)
        round_rect(draw, (95, 570, 985, 1120), fill="#0D3B2E", outline=GREEN, radius=46, width=7)
        draw_center(draw, 650, script.get("correct_answer", ""), font(170, True), AMBER, 800)
        draw_center(draw, 860, script.get("answer_text", ""), font(48), WHITE, 780, 12)
        draw_center(draw, 1280, "Did you get it right?", font(44, True), AMBER, 850)
    elif kind == "rapid_answer":
        draw_center(draw, 330, "RAPID ANSWERS", font(72, True), GREEN, 900)
        round_rect(draw, (90, 540, 990, 1260), fill="#0D3B2E", outline=GREEN, radius=42, width=6)
        y = 620
        for line in wrap(draw, section["text"], font(44), 820):
            box = draw.textbbox((0, 0), line, font=font(44))
            draw.text(((W - (box[2] - box[0])) / 2, y), line, font=font(44), fill=WHITE)
            y += 62
        draw_center(draw, 1370, "How many did you score?", font(44, True), AMBER, 850)
    elif kind in {"explanation", "mistake"}:
        heading = "WHY THIS IS CORRECT" if kind == "explanation" else "COMMON TRAP"
        draw.text((70, 290), heading, font=font(52, True), fill=accent)
        y = 390
        for line in wrap(draw, section["text"], font(43), 930):
            draw.text((75, y), line, font=font(43), fill=WHITE)
            y += 62
        if kind == "explanation":
            if soil_related(script):
                draw_soil_diagram(draw, (110, 1260, 970, 1690))
            else:
                draw_neutral_exam_visual(draw, (110, 1260, 970, 1690))
    elif kind == "takeaway":
        draw_center(draw, 390, "KEY TAKEAWAY", font(72, True), AMBER, 900)
        draw_center(draw, 650, section["text"], font(46), WHITE, 850, 14)
        round_rect(draw, (170, 1280, 910, 1435), fill=NAVY2, outline=GREEN, radius=42, width=4)
        draw_center(draw, 1335, "FOLLOW FOR DAILY REVISION", font(38, True), GREEN, 700)
    else:
        draw_center(draw, 420, section["text"], font(48), WHITE, 880)

    # platform safety shading at bottom, behind only non-critical branding
    draw.rectangle((0, 1710, W, H), fill=(7, 22, 38))
    draw.text((54, 1780), script["format_name"].upper(), font=font(28, True), fill=MUTED)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def probe_json(path: Path) -> dict:
    out = subprocess.check_output(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)], text=True)
    return json.loads(out)


def srt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000); m, rem = divmod(rem, 60000); s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def caption_chunks(text: str, max_words: int = 7) -> list[str]:
    words = re.sub(r"\s+", " ", text).strip().split()
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]


def write_captions(timeline: list[dict], path: Path) -> None:
    cues, idx = [], 1
    for item in timeline:
        if not item.get("caption"):
            continue
        chunks = caption_chunks(item["caption"])
        total = sum(len(c) for c in chunks) or 1
        t = item["start"]
        for c in chunks:
            dur = item["duration"] * len(c) / total
            end = min(item["end"] - 0.04, t + dur)
            cues.append(f"{idx}\n{srt_ts(t)} --> {srt_ts(end)}\n{c}\n")
            idx += 1
            t = end
    path.write_text("\n".join(cues), encoding="utf-8")


def encode_image_segment(frame: Path, audio: Path | None, duration: float, out: Path) -> None:
    cmd = ["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(frame)]
    if audio:
        cmd += ["-i", str(audio)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
    cmd += [
        "-t", f"{duration:.3f}", "-vf", "scale=1080:1920,zoompan=z='1+0.018*in/30':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "1",
        "-pix_fmt", "yuv420p", "-video_track_timescale", "30", str(out)
    ]
    run(cmd)


def concat_segments(parts: list[Path], audio: Path, captions: Path, out: Path) -> None:
    lst = out.parent / "concat.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(audio),
        "-vf", f"subtitles={captions}:force_style='FontSize=7,PrimaryColour=&H00FFFFFF,OutlineColour=&H90000000,BorderStyle=3,Outline=1,Shadow=0,MarginV=45,Alignment=2'",
        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "1", "-pix_fmt", "yuv420p",
        "-shortest", "-movflags", "+faststart", "-video_track_timescale", "30", str(out)
    ])


def build_master_audio(items: list[dict], out: Path) -> None:
    inputs, filters, labels = [], [], []
    for i, item in enumerate(items):
        inputs += ["-i", str(item["audio"])]
        filters.append(f"[{i}:a]aresample=48000,apad=pad_dur={item['duration']:.3f},atrim=0:{item['duration']:.3f}[a{i}]")
        labels.append(f"[a{i}]")
    filters.append("".join(labels) + f"concat=n={len(items)}:v=0:a=1[out]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "1", str(out)])


def production_id(format_name: str, question: dict) -> str:
    return f"{format_name}-{question.get('question_id', 'q')}-{sha(question.get('question', ''))[:6]}"


def produce_short(answer_json: Path, format_name: str, root: Path, force: bool = False, question_id: str | None = None) -> dict:
    paper, questions = load_answer_bank(answer_json)
    paper_meta = paper if isinstance(paper, dict) else {"paper_id": str(paper)}
    shorts_root = root / "data" / "shorts"
    cal_path = shorts_root / "content-calendar.json"
    cal = load_calendar(cal_path)
    q = next((x for x in questions if x.get("question_id") == question_id), None) if question_id else select_question(questions, format_name, cal)
    if q is None:
        raise RuntimeError(f"question {question_id} not found in answer bank")
    cid = production_id(format_name, q)
    key = content_key(format_name, [q["question_id"]])
    if q["question_id"] in cal.get("covered", {}).get(format_name, []) and not force:
        raise RuntimeError("content already covered; refusing near-duplicate")

    work = shorts_root / cid
    for sub in ["frames", "audio", "segments", "assets", "captions"]:
        (work / sub).mkdir(parents=True, exist_ok=True)
    script_questions = sorted(questions, key=lambda x: len(x.get("question", ""))) if format_name == "rapid_fire" else questions
    script = build_script(format_name, q, script_questions)
    paper_id = paper_meta.get("paper_id", "")
    subject = paper_meta.get("subject") or ("agriculture" if "agriculture" in paper_id else "revision")
    grade_match = re.search(r"grade(\d+)", paper_id)
    script["subject"] = subject
    script["grade"] = str(paper_meta.get("grade") or (grade_match.group(1) if grade_match else "7"))
    script["source_answer_json"] = str(answer_json)
    script["related_longform"] = "grade7-agriculture-end-t2-2026"
    script["options"] = q.get("options", {})
    script["content_key"] = key
    (work / "script.json").write_text(json.dumps(script, indent=2))

    # Synthesize narration sections, then measure actual audio rather than trusting estimates.
    narration_sections = [dict(s, text=s["text"]) for s in script["sections"] if s["kind"] != "countdown"]
    audio_paths = synthesize_sections(narration_sections, VOICE, FALLBACK_VOICE, work / "audio", rate="+8%")
    audio_by_id = {s["id"]: p for s, p in zip(narration_sections, audio_paths)}

    timeline = []
    cursor = 0.0
    frame_jobs = []
    audio_items = []
    tick = root / "data/sfx/tick-1s.mp3"
    ding = root / "data/sfx/ding.mp3"
    idx = 0
    for section in script["sections"]:
        if section["kind"] == "countdown":
            # Five one-second visual beats, each paired with the existing one-second tick asset.
            for n in range(5, 0, -1):
                idx += 1
                frame = work / "frames" / f"{idx:02d}-count-{n}.png"
                render_frame(script, section, frame, countdown=n)
                seg = work / "segments" / f"{idx:02d}-count-{n}.mp4"
                frame_jobs.append((frame, tick if tick.exists() else None, 1.0, seg))
                audio_items.append({"audio": tick if tick.exists() else ding, "duration": 1.0})
                timeline.append({"id": f"count-{n}", "kind": "countdown", "start": cursor, "end": cursor + 1, "duration": 1.0, "caption": None})
                cursor += 1
            continue
        idx += 1
        audio = audio_by_id[section["id"]]
        dur = audio_duration(audio)
        # Keep a small visual settling tail, but never below the section's target minimum.
        dur = max(dur + 0.25, min(section.get("target", dur + 0.25), dur + 1.2))
        frame = work / "frames" / f"{idx:02d}-{section['id']}.png"
        render_frame(script, section, frame)
        seg = work / "segments" / f"{idx:02d}-{section['id']}.mp4"
        frame_jobs.append((frame, audio, dur, seg))
        audio_items.append({"audio": audio, "duration": dur})
        timeline.append({"id": section["id"], "kind": section["kind"], "start": cursor, "end": cursor + dur, "duration": dur, "caption": section["text"]})
        cursor += dur

    # Independent beat encodes can overlap. Keep concurrency modest because x264
    # already uses multiple threads on this small Ubuntu production machine.
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda job: encode_image_segment(*job) if not job[3].exists() else job[3], frame_jobs))

    master_audio = work / "audio" / "master.m4a"
    build_master_audio(audio_items, master_audio)
    captions = work / "captions" / "captions.srt"
    write_captions(timeline, captions)
    final = work / f"{cid}.mp4"
    concat_segments([j[3] for j in frame_jobs], master_audio, captions, final)

    actual = probe_json(final)
    duration = float(actual["format"]["duration"])
    if not 44.5 <= duration <= 59.5:
        raise RuntimeError(f"short duration {duration:.2f}s outside target 45-59s")

    cover = work / "assets" / "cover-frame.png"
    if frame_jobs:
        shutil.copy2(frame_jobs[0][0], cover)

    manifest = {
        "content_id": cid,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "format": format_name,
        "format_name": FORMAT_NAMES[format_name],
        "production_version": SHORTS_VERSION,
        "question_id": q["question_id"],
        "question_number": q.get("question_number"),
        "subject": script["subject"],
        "grade": script["grade"],
        "topic": script["topic"],
        "related_longform": script["related_longform"],
        "source_answer_json": str(answer_json),
        "video_path": str(final),
        "duration_s": duration,
        "resolution": [W, H],
        "fps": FPS,
        "script_path": str(work / "script.json"),
        "captions_path": str(captions),
        "timeline": timeline,
        "assets": {
            "frames": [str(j[0]) for j in frame_jobs],
            "audio": [str(x["audio"]) for x in audio_items if x.get("audio")],
            "tick_sfx": str(tick) if tick.exists() else None,
            "cover_frame": str(cover) if cover.exists() else None,
        },
        "licensing": {"diagram": "generated in-house with PIL", "tick_sfx": "generated in-house ffmpeg asset"},
        "youtube_metadata": youtube_metadata(script),
    }
    (work / "production-manifest.json").write_text(json.dumps(manifest, indent=2))

    covered = cal.setdefault("covered", {}).setdefault(format_name, [])
    if q["question_id"] not in covered:
        covered.append(q["question_id"])
    item = {"content_id": cid, "format": format_name, "question_id": q["question_id"], "content_key": key, "created_at": manifest["created_at"], "status": "produced"}
    items = [x for x in cal.setdefault("items", []) if x.get("content_id") != cid]
    items.append(item)
    cal["items"] = items
    save_calendar(cal_path, cal)
    return manifest


def youtube_metadata(script: dict) -> dict:
    grade = script.get("grade", "7")
    subject = script.get("subject", "revision").title()
    qno = script.get("question_number")
    title = f"Grade {grade} {subject}: Can You Get This Exam Question Right? #shorts"
    description = (
        f"Quick Grade {grade} {subject} revision challenge.\n\n"
        f"Question {qno}: attempt it before the answer reveal, then learn the key exam takeaway.\n\n"
        "Watch the full revision walkthroughs on Excel with Tr Collo for complete practice papers.\n\n"
        "#shorts #cbc #revision #kenyaeducation #examprep"
    )
    return {"title": title, "description": description, "tags": ["shorts", "CBC revision", subject, f"Grade {grade}", "Kenya education"], "privacy": "private"}
