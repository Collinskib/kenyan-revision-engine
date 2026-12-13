from __future__ import annotations

import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NAVY_2 = "#0D2B45"
GREEN = "#35D399"
WHITE = "#F8FAFC"


def run(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as exc:
        message = exc.stderr[-2000:] if exc.stderr else str(exc)
        raise RuntimeError(f"command failed: {' '.join(cmd[:3])} ...\n{message}") from exc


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


def write_srt(sections: list[dict], timeline_durations: list[float], out_path: Path,
              speech_durations: list[float] | None = None) -> None:
    cues = []
    cursor = 0.0
    idx = 1
    speech_durations = speech_durations or timeline_durations
    for section, duration, speech_duration in zip(sections, timeline_durations, speech_durations):
        sentences = split_sentences(section["text"])
        if not sentences:
            cursor += duration
            continue
        caption_window = min(duration, speech_duration)
        total_chars = sum(len(s) for s in sentences)
        local = cursor
        section_end = cursor + caption_window
        for sentence in sentences:
            share = len(sentence) / total_chars if total_chars else 1 / len(sentences)
            end = min(section_end, local + caption_window * share)
            cues.append(f"{idx}\n{srt_timestamp(local)} --> {srt_timestamp(end)}\n{sentence}\n")
            idx += 1
            local = end
        cursor += duration
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(cues), encoding="utf-8")


def draw_centered(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str,
                  fnt: ImageFont.FreeTypeFont, fill=WHITE) -> None:
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=fnt)
    x = x0 + ((x1 - x0) - (bbox[2] - bbox[0])) // 2
    y = y0 + ((y1 - y0) - (bbox[3] - bbox[1])) // 2 - bbox[1]
    draw.text((x, y), text, font=fnt, fill=fill)


def build_countdown_frames(slide_path: Path, frames_dir: Path, seconds: int = 10) -> None:
    frames_dir.mkdir(parents=True, exist_ok=True)
    base = Image.open(slide_path).convert("RGB")
    for idx in range(seconds):
        remaining = seconds - idx
        frame = base.copy()
        draw = ImageDraw.Draw(frame)
        draw.ellipse((1545, 410, 1785, 650), fill=NAVY_2, outline=GREEN, width=7)
        fnt = ImageFont.truetype(FONT_BOLD, 100)
        draw_centered(draw, (1545, 410, 1785, 650), str(remaining), fnt, WHITE)
        frame.save(frames_dir / f"count_{idx:02d}.png")


def encode_attempt_section(slide: Path, audio: Path, target: Path, fps: int, seconds: int = 10) -> None:
    frames_dir = target.parent / "countdown_frames"
    build_countdown_frames(slide, frames_dir, seconds)
    audio_filter = (
        "[1:a]loudnorm=I=-16:TP=-1.0:LRA=11,aresample=48000,"
        f"apad,atrim=0:{seconds},asetpts=PTS-STARTPTS[a]"
    )
    run([
        "ffmpeg", "-y", "-framerate", "1", "-i", str(frames_dir / "count_%02d.png"),
        "-i", str(audio), "-filter_complex", audio_filter,
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p", "-r", str(fps), "-t", str(seconds),
        "-movflags", "+faststart", str(target)
    ])


def encode_standard_section(slide: Path, audio: Path, target: Path, fps: int, fade_in: bool = False,
                            min_duration: float = 0) -> None:
    video_args = ["-vf", "fade=t=in:st=0:d=0.25"] if fade_in else []
    duration = max(audio_duration(audio), float(min_duration or 0))
    audio_filter = (
        "loudnorm=I=-16:TP=-1.0:LRA=11,aresample=48000,"
        f"apad,atrim=0:{duration}"
    )
    run([
        "ffmpeg", "-y", "-loop", "1", "-framerate", str(fps), "-i", str(slide),
        "-i", str(audio), *video_args, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-af", audio_filter,
        "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p", "-t", f"{duration:.3f}",
        "-movflags", "+faststart", str(target)
    ])


def subtitle_path_arg(path: Path) -> str:
    return str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def build_video(sections: list[dict], audio_paths: list[Path], slide_paths: list[Path], out_dir: Path, final_path: Path,
                width: int = 1920, height: int = 1080, fps: int = 30) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    final_path.parent.mkdir(parents=True, exist_ok=True)
    speech_durations = [audio_duration(path) for path in audio_paths]
    timeline_durations = [
        max(duration, float(section.get("min_duration", 0)))
        for section, duration in zip(sections, speech_durations)
    ]
    section_videos = []
    for idx, (section, slide, audio) in enumerate(zip(sections, slide_paths, audio_paths), start=1):
        target = out_dir / f"{idx:02d}-{section['id']}.mp4"
        if section.get("kind") == "attempt":
            encode_attempt_section(slide, audio, target, fps, int(section.get("min_duration", 10)))
        else:
            encode_standard_section(slide, audio, target, fps, section.get("kind") == "answer", section.get("min_duration", 0))
        section_videos.append(target)
    concat_file = out_dir / "concat.txt"
    concat_file.write_text("".join(f"file '{path.resolve()}'\n" for path in section_videos), encoding="utf-8")
    temp_path = final_path.with_name(final_path.stem + ".nocaptions.mp4")
    try:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", "-movflags", "+faststart", str(temp_path)])
    except RuntimeError:
        run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp_path)
        ])
    srt_path = final_path.with_suffix(".srt")
    write_srt(sections, timeline_durations, srt_path, speech_durations)
    subtitle_filter = (
        f"subtitles={subtitle_path_arg(srt_path)}:"
        "force_style='FontName=DejaVu Sans,FontSize=12,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&HA0000000,BackColour=&HA0000000,BorderStyle=4,Outline=1,Shadow=0,MarginV=26'"
    )
    run([
        "ffmpeg", "-y", "-i", str(temp_path), "-vf", subtitle_filter,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "copy",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final_path)
    ])
    return {"video": str(final_path), "srt": str(srt_path), "duration": sum(timeline_durations), "sections": len(sections)}
