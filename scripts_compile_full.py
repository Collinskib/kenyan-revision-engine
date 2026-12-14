"""Compile all Section A question videos into one full-paper revision video."""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.tts import synthesize  # noqa: E402
from revision_engine.video import run  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

NAVY = "#0A1F33"
GREEN = "#35D399"
WHITE = "#F8FAFC"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def title_card(path: Path, lines: list[str], sub: str = ""):
    img = Image.new("RGB", (1920, 1080), NAVY)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 1920, 14), fill=GREEN)
    draw.ellipse((1570, -260, 2070, 240), fill="#0D2B45")
    draw.ellipse((-180, 830, 300, 1310), fill="#0D2B45")
    y = 400 - 40 * (len(lines) - 1)
    for line in lines:
        fnt = ImageFont.truetype(FONT_BOLD, 88)
        bbox = draw.textbbox((0, 0), line, font=fnt)
        draw.text(((1920 - (bbox[2] - bbox[0])) // 2, y), line, font=fnt, fill=WHITE)
        y += 120
    if sub:
        fnt = ImageFont.truetype(FONT_BOLD, 42)
        bbox = draw.textbbox((0, 0), sub, font=fnt)
        draw.text(((1920 - (bbox[2] - bbox[0])) // 2, y + 60), sub, font=fnt, fill=GREEN)
    img.save(path)


def main():
    out_dir = ROOT / "data" / "final"
    intro_slide = out_dir / "intro-card.png"
    title_card(intro_slide, ["Grade 7 Agriculture", "Full Paper Revision"], "Section A - 20 questions, step by step")
    intro_audio = out_dir / "intro-audio.mp3"
    if not intro_audio.exists():
        asyncio.run(synthesize(
            "Welcome to this Grade 7 Agriculture full paper revision. Twenty questions, step by step. Choose your answer before each countdown ends. Let us begin.",
            "en-KE-ChilembaNeural", intro_audio, rate="+5%"))
    intro_video = out_dir / "intro.mp4"
    run([
        "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(intro_slide), "-i", str(intro_audio),
        "-af", "loudnorm=I=-16:TP=-1.0:LRA=11,aresample=48000,apad",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-pix_fmt", "yuv420p", "-shortest", "-movflags", "+faststart", str(intro_video),
    ])
    parts = [intro_video]
    missing = []
    for i in range(1, 21):
        qid = f"q{i:03d}"
        video = out_dir / f"{qid}-grade7-agriculture-revision.mp4"
        if video.exists():
            parts.append(video)
        else:
            missing.append(qid)
    concat = out_dir / "concat-full.txt"
    concat.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    final = out_dir / "grade7-agriculture-full-paper-revision.mp4"
    try:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", "-movflags", "+faststart", str(final)])
    except RuntimeError:
        run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final),
        ])
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(final)],
        check=True, stdout=subprocess.PIPE, text=True)
    print(json.dumps({"video": str(final), "duration_seconds": round(float(probe.stdout.strip()), 1), "parts": len(parts), "missing": missing}, indent=2))


if __name__ == "__main__":
    main()
