from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def audio_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return float(result.stdout.strip())


def split_sentences(text: str) -> list[str]:
    # Preserve deliberate line breaks (useful for answer options), then split sentences.
    pieces = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.match(r"^[A-Z]\.\s+", line):
            pieces.append(line)
        else:
            pieces.extend(re.split(r"(?<=[.!?])\s+", line))
    return [p.strip() for p in pieces if p.strip()]


def srt_timestamp(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, rem = divmod(millis, 3600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def write_srt(sections: list[dict], durations: list[float], out_path: Path) -> None:
    cues = []
    cursor = 0.0
    idx = 1
    for section, duration in zip(sections, durations):
        sentences = split_sentences(section["text"])
        if not sentences:
            cursor += duration
            continue
        total_chars = sum(len(s) for s in sentences)
        local = cursor
        for sentence in sentences:
            share = len(sentence) / total_chars if total_chars else 1 / len(sentences)
            end = min(cursor + duration, local + duration * share)
            cues.append(f"{idx}\n{srt_timestamp(local)} --> {srt_timestamp(end)}\n{sentence}\n")
            idx += 1
            local = end
        cursor += duration
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(cues), encoding="utf-8")


def build_video(sections: list[dict], audio_paths: list[Path], slide_paths: list[Path], out_dir: Path, final_path: Path,
                width: int = 1920, height: int = 1080, fps: int = 30) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    final_path.parent.mkdir(parents=True, exist_ok=True)
    durations = [audio_duration(path) for path in audio_paths]
    section_videos = []
    for idx, (slide, audio, duration) in enumerate(zip(slide_paths, audio_paths, durations), start=1):
        target = out_dir / f"{idx:02d}-{sections[idx-1]['id']}.mp4"
        run([
            "ffmpeg", "-y", "-loop", "1", "-framerate", str(fps), "-i", str(slide),
            "-i", str(audio), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p", "-shortest",
            "-movflags", "+faststart", str(target)
        ])
        section_videos.append(target)
    concat_file = out_dir / "concat.txt"
    concat_file.write_text("".join(f"file '{path.resolve()}'\n" for path in section_videos), encoding="utf-8")
    try:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", "-movflags", "+faststart", str(final_path)])
    except subprocess.CalledProcessError:
        run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final_path)
        ])
    srt_path = final_path.with_suffix(".srt")
    write_srt(sections, durations, srt_path)
    return {"video": str(final_path), "srt": str(srt_path), "duration": sum(durations), "sections": len(sections)}
