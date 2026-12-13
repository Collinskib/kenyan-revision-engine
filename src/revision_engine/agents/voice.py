"""Voice production agent: synthesizes narration and QC-checks the audio.

Wraps the existing edge-tts synthesizer, then verifies each clip the way a
careful producer would before handing it to the video stage.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .base import Issue, Report
from ..video import audio_duration


def silence_ratio(path: Path) -> float:
    """Share of the clip that is near-silence, via ffmpeg silencedetect."""
    result = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", "silencedetect=noise=-35dB:d=0.4", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    total = audio_duration(path)
    if total <= 0:
        return 1.0
    silent = 0.0
    for line in result.stderr.splitlines():
        if "silence_end" in line and "silence_duration" in line:
            try:
                silent += float(line.split("silence_duration:")[1].split()[0])
            except (ValueError, IndexError):
                pass
    return min(silent / total, 1.0)


def voice_production_report(sections: list[dict], audio_paths: list[Path]) -> Report:
    issues: list[Issue] = []
    metrics = {"sections": []}
    for section, path in zip(sections, audio_paths):
        sid = section.get("id")
        if not path.exists() or path.stat().st_size < 1000:
            issues.append(Issue("audio_missing", "P0", f"Audio clip missing or empty for '{sid}'", sid, detail={"path": str(path)}))
            continue
        duration = audio_duration(path)
        words = len(section.get("text", "").split())
        wps = words / duration if duration else 0
        silence = silence_ratio(path)
        metrics["sections"].append({"id": sid, "duration": round(duration, 2), "words_per_second": round(wps, 2), "silence_ratio": round(silence, 2)})
        if wps > 4.2:
            issues.append(Issue("speech_too_fast", "P1", f"'{sid}' narrated at {wps:.1f} words/sec - too fast for Grade 7 listeners", sid, detail={"wps": round(wps, 2)}))
        elif wps < 1.2 and words > 3:
            issues.append(Issue("speech_too_slow", "P2", f"'{sid}' narrated at {wps:.1f} words/sec - unusually slow, check TTS output", sid, detail={"wps": round(wps, 2)}))
        if silence > 0.45:
            issues.append(Issue("excess_silence", "P1", f"'{sid}' is {silence:.0%} silence - likely a TTS generation problem", sid, detail={"silence_ratio": round(silence, 2)}))
    passed = not any(i.severity == "P0" for i in issues)
    return Report(agent="voice", passed=passed, issues=issues, metrics=metrics)
