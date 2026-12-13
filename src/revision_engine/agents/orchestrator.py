"""Production orchestrator: runs the agent loop end to end.

Stages:
  1. scriptwriter   - draft the teaching script (deterministic or future LLM)
  2. script critic  - slop / repetition / retention / letter-reference review
  3. script editor  - auto-fix what is safe, loop back to the critic
  4. voice agent    - synthesize narration, QC every clip, retry failures
  5. video agent    - render slides and assemble the video
  6. video reviewer - inspect the result; content problems route back to
                      the script stage for one more pass, within budget
  7. final QC gate  - existing qc validation + production report

Free tools only: all critics are deterministic/local. The ReviewBrain
protocol documents where an open-source LLM (e.g. the Kaggle GPU worker)
can later plug in for judgement-level critique.
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

from .base import Report
from .script_critic import critique_script
from .script_editor import edit_script
from .voice import voice_production_report
from .video_review import review_video
from ..qc import validate_sample
from ..scriptwriter import build_script
from ..slides import make_slides
from ..tts import synthesize_sections, synthesize
from ..video import build_video

MAX_SCRIPT_ROUNDS = 3
MAX_VIDEO_ROUNDS = 2


def produce(question_id: str, answer: dict, crop_path: Path, cfg: dict, root: Path) -> dict:
    log: list[dict] = []

    # --- Stage 1-3: script loop ------------------------------------------
    sections = build_script(question_id, answer)
    script_report = critique_script(sections, answer)
    rounds = 0
    while rounds < MAX_SCRIPT_ROUNDS and (not script_report.passed or any(i.fixable for i in script_report.issues)):
        sections, edit_result = edit_script(sections, answer, script_report)
        log.append({"stage": "script_editor", "round": rounds + 1, **edit_result})
        if not edit_result["applied_fixes"]:
            break
        script_report = critique_script(sections, answer)
        rounds += 1
    log.append({"stage": "script_critic", "rounds": rounds + 1, **script_report.as_dict()})

    script_dir = root / "data" / "scripts"
    script_dir.mkdir(parents=True, exist_ok=True)
    (script_dir / f"{question_id}.json").write_text(json.dumps(sections, indent=2), encoding="utf-8")

    # --- Stage 4: voice ---------------------------------------------------
    audio_dir = root / "data" / "audio" / question_id
    audio_paths = synthesize_sections(sections, cfg["voice"], cfg["fallback_voice"], audio_dir, cfg.get("tts_rate", "+0%"))
    voice_report = voice_production_report(sections, audio_paths)

    retries = []
    for issue in list(voice_report.issues):
        if issue.check in {"audio_missing", "excess_silence"} and issue.section_id:
            idx = next((i for i, s in enumerate(sections) if s["id"] == issue.section_id), None)
            if idx is not None:
                target = audio_paths[idx]
                target.unlink(missing_ok=True)
                try:
                    asyncio.run(synthesize(sections[idx]["text"], cfg["fallback_voice"], target, rate=cfg.get("tts_rate", "+0%")))
                    retries.append({"section": issue.section_id, "voice": cfg["fallback_voice"]})
                    time.sleep(0.8)
                except Exception as exc:  # noqa: BLE001 - record and continue to report
                    retries.append({"section": issue.section_id, "error": str(exc)})
    if retries:
        voice_report = voice_production_report(sections, audio_paths)
    voice_report.notes.append(f"retries: {retries}" if retries else "no retries needed")
    log.append({"stage": "voice", **voice_report.as_dict()})

    # --- Stage 5-6: video build + review loop -----------------------------
    video_info = None
    review = None
    for video_round in range(1, MAX_VIDEO_ROUNDS + 1):
        slide_paths = make_slides(sections, crop_path, root / "data" / "slides" / question_id)
        video_info = build_video(
            sections, audio_paths, slide_paths,
            root / "data" / "video_sections" / question_id,
            root / "data" / "final" / f"{question_id}-grade7-agriculture-revision.mp4",
            cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"],
        )
        review = review_video(sections, audio_paths, Path(video_info["video"]), Path(video_info["srt"]))
        log.append({"stage": "video_reviewer", "round": video_round, **review.as_dict()})
        routed = [i for i in review.issues if i.detail.get("route") == "script_stage" and i.severity in {"P0", "P1"}]
        if not routed or video_round == MAX_VIDEO_ROUNDS:
            break
        # Route content problems back through the script loop once more.
        script_report = critique_script(sections, answer)
        sections, edit_result = edit_script(sections, answer, script_report)
        log.append({"stage": "script_editor", "round": f"video-{video_round}", **edit_result})
        if not edit_result["applied_fixes"]:
            break
        audio_paths = synthesize_sections(sections, cfg["voice"], cfg["fallback_voice"], audio_dir, cfg.get("tts_rate", "+0%"))

    # --- Stage 7: final QC gate -------------------------------------------
    qc = validate_sample(crop_path, audio_paths, Path(video_info["video"]), Path(video_info["srt"]), root / "data" / "qc", sections)

    open_issues = [i for entry in log for i in entry.get("issues", []) if i.get("severity") in {"P0", "P1"}]
    verdict = (
        "approved_for_human_review"
        if qc["overall_passed"] and not any(i.get("severity") in {"P0", "P1"} for i in open_issues)
        else "needs_attention"
    )
    report = {
        "question_id": question_id,
        "verdict": verdict,
        "script_rounds": rounds + 1,
        "agent_log": log,
        "open_p0_p1_count": len(open_issues),
        "human_gates": ["listen_check_narration", "source_rights_review"],
        "video": video_info,
        "qc_passed": qc["overall_passed"],
    }
    report_path = root / "data" / "qc" / f"{question_id}-production-report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["report_path"] = str(report_path)
    return report
