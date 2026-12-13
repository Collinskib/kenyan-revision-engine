"""Video reviewer agent: inspects the assembled video like a retention editor.

Encodes the measurable parts of the ChatGPT/Gemini reviews: runtime budget,
setup length, elimination stretch, caption presence, encoding integrity and
visual variety. Content-level problems are routed back to the script stage
rather than patched over.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .base import Issue, Report
from ..video import audio_duration


def probe_video(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
         "-of", "json", str(path)],
        check=True, stdout=subprocess.PIPE, text=True,
    )
    import json
    return json.loads(result.stdout)


def review_video(sections: list[dict], audio_paths: list[Path], final_video: Path, srt_path: Path,
                 target_band: tuple[float, float] = (60.0, 100.0)) -> Report:
    issues: list[Issue] = []
    metrics: dict = {}

    speech = [audio_duration(p) for p in audio_paths]
    timeline = [max(d, float(s.get("min_duration", 0))) for s, d in zip(sections, speech)]
    phase_seconds: dict[str, float] = {}
    for section, dur in zip(sections, timeline):
        phase_seconds[section.get("kind", "other")] = phase_seconds.get(section.get("kind", "other"), 0) + dur
    total = sum(timeline)
    setup = sum(dur for s, dur in zip(sections, timeline) if s.get("kind") in {"hook", "question", "options"})
    elimination = sum(dur for s, dur in zip(sections, timeline) if s.get("kind") == "eliminate")
    metrics.update({
        "total_seconds": round(total, 1),
        "setup_seconds": round(setup, 1),
        "elimination_seconds": round(elimination, 1),
        "phase_seconds": {k: round(v, 1) for k, v in phase_seconds.items()},
    })

    if total > target_band[1]:
        issues.append(Issue("runtime_over_budget", "P1",
                            f"Video runs {total:.0f}s - above the {target_band[1]:.0f}s retention ceiling; tighten script or remove a redundant section",
                            fixable=False, detail={"route": "script_stage", "total": round(total, 1)}))
    if total < target_band[0]:
        issues.append(Issue("runtime_under_budget", "P2",
                            f"Video runs {total:.0f}s - shorter than the {target_band[0]:.0f}s teaching floor; check nothing essential was cut",
                            detail={"total": round(total, 1)}))
    if setup > 18:
        issues.append(Issue("setup_overrun", "P1",
                            f"Passive setup (hook + question + options) takes {setup:.0f}s before the learner attempt; tighten read-aloud or trim filler",
                            fixable=False, detail={"route": "script_stage"}))
    if elimination > 24:
        issues.append(Issue("elimination_overrun", "P1",
                            f"Elimination phase runs {elimination:.0f}s; consider tighter elimination wording in the script",
                            fixable=False, detail={"route": "script_stage"}))

    if final_video.exists():
        probe = probe_video(final_video)
        video_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), {})
        audio_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), {})
        metrics["probe"] = {"width": video_stream.get("width"), "height": video_stream.get("height"),
                            "video_codec": video_stream.get("codec_name"), "audio_codec": audio_stream.get("codec_name")}
        if video_stream.get("width") != 1920 or video_stream.get("height") != 1080:
            issues.append(Issue("wrong_resolution", "P0", f"Video is {video_stream.get('width')}x{video_stream.get('height')}, expected 1920x1080"))
        if audio_stream.get("codec_name") != "aac":
            issues.append(Issue("wrong_audio_codec", "P0", f"Audio codec is {audio_stream.get('codec_name')}, expected aac"))
    else:
        issues.append(Issue("video_missing", "P0", "Final video file does not exist"))

    if srt_path.exists():
        cues = srt_path.read_text(encoding="utf-8").count("-->")
        metrics["caption_cues"] = cues
        if cues < len(sections):
            issues.append(Issue("sparse_captions", "P1", f"Only {cues} caption cues for {len(sections)} sections - captions may be missing"))
    else:
        issues.append(Issue("captions_missing", "P0", "Caption file does not exist"))

    static_ratio = sum(dur for s, dur in zip(sections, timeline) if s.get("kind") != "attempt") / total if total else 0
    metrics["static_visual_ratio"] = round(static_ratio, 2)
    if static_ratio > 0.85:
        issues.append(Issue("low_visual_variety", "P2",
                            f"{static_ratio:.0%} of the runtime is static slides; consider progressive diagram animation (Gemini P1 polish item)",
                            detail={"note": "requires slide-animation feature work, not auto-fixable"}))

    passed = not any(i.severity == "P0" for i in issues)
    return Report(agent="video_reviewer", passed=passed, issues=issues, metrics=metrics)
