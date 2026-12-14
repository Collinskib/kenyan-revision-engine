"""Compile all Section A question videos into one full-paper revision video."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import ImageDraw  # noqa: E402
from revision_engine.slides import base_slide, NAVY, GREEN, WHITE, AMBER, W, H  # noqa: E402

INTRO_SECONDS = 5
FPS = 30


def font(size):
    from PIL import ImageFont
    for path in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_intro(target: Path) -> None:
    img, draw = base_slide()
    title = font(92)
    sub = font(48)
    small = font(38)
    lines = [
        ("GRADE 7 AGRICULTURE", title, AMBER, H // 2 - 200),
        ("End of Term 2 - 2026", sub, WHITE, H // 2 - 60),
        ("SECTION A  -  20 QUESTIONS", sub, GREEN, H // 2 + 40),
        ("Full worked revision - pause, attempt, learn", small, WHITE, H // 2 + 150),
    ]
    for text, f, color, y in lines:
        box = draw.textbbox((0, 0), text, font=f)
        draw.text(((W - (box[2] - box[0])) // 2, y), text, font=f, fill=color)
    img.save(target)


def make_intro_clip(png: Path, target: Path) -> None:
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(png),
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
        "-vf", "scale=1920:1080", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-t", str(INTRO_SECONDS), "-movflags", "+faststart", str(target),
    ], check=True, capture_output=True)


def main() -> None:
    final_dir = ROOT / "data" / "final"
    parts = []
    missing = []
    for i in range(1, 21):
        p = final_dir / f"q{i:03d}-grade7-agriculture-revision.mp4"
        (parts if p.exists() else missing).append(p)
    if missing:
        print(f"MISSING: {[p.name for p in missing]}")
        sys.exit(1)

    intro_png = final_dir / "compile-intro.png"
    intro_mp4 = final_dir / "compile-intro.mp4"
    build_intro(intro_png)
    make_intro_clip(intro_png, intro_mp4)

    lst = final_dir / "compile-list.txt"
    entries = [intro_mp4] + parts
    lst.write_text("".join(f"file '{p}'\n" for p in entries))

    out = final_dir / "grade7-agriculture-end-t2-2026-sectionA-full-revision.mp4"
    # Full re-encode, never stream-copy: concat stream-copy leaves timestamp
    # discontinuities at the seams, and YouTube's transcoder abandons such
    # uploads (video still plays but Studio locks editing and HD processing).
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-video_track_timescale", "30", str(out),
    ], check=True, capture_output=True)

    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(out),
    ], capture_output=True, text=True, check=True)
    print(f"OUTPUT: {out}")
    print(f"TOTAL RUNTIME: {float(probe.stdout.strip()) / 60:.1f} minutes")


if __name__ == "__main__":
    main()
