"""Scene-based continuous walkthrough renderer.

Unlike the per-question pipeline, this renders a single continuous revision
video: beats of narration composited with Pixabay B-roll / paper diagrams and
overlay cards, encoded with a slow zoom for motion, then concatenated with a
full re-encode (never stream copy - YouTube abandons such uploads).
"""
import hashlib
import re
import json
import subprocess
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
NAVY = "#0B1E33"
NAVY_2 = "#122C49"
CARD = "#14304F"
GREEN = "#16A34A"
GREEN_BRIGHT = "#34D399"
AMBER = "#F59E0B"
WHITE = "#F8FAFC"
MUTED = "#B7C4D1"
CAPTION_SAFE_TOP = 950  # keep critical content above this; captions burn at the bottom


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REGULAR, size)


def pixabay_key() -> str:
    return Path.home().joinpath(".pixabay/api_key").read_text().strip()


def fetch_pixabay_image(query: str, cache_dir: Path, min_width: int = 1280) -> Path:
    """Download a size-appropriate image: the smallest rendition that covers the
    placement (~1100px wide half-screen panel), never the maximum quality."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(query.encode()).hexdigest()[:12]
    cached = cache_dir / f"{key}.jpg"
    if cached.exists():
        return cached
    resp = requests.get(
        "https://pixabay.com/api/",
        params={"key": pixabay_key(), "q": query, "image_type": "photo",
                "per_page": 5, "safesearch": "true", "orientation": "horizontal"},
        timeout=30,
    )
    resp.raise_for_status()
    hits = resp.json().get("hits", [])
    if not hits:
        # retry as illustration if no photo
        resp = requests.get(
            "https://pixabay.com/api/",
            params={"key": pixabay_key(), "q": query, "per_page": 5, "safesearch": "true"},
            timeout=30,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"pixabay: no hits for {query!r}")
    hit = hits[0]
    # largeImageURL is ~1280px (mid-tier, covers half-screen); webformatURL 640 as fallback.
    url = hit.get("largeImageURL") or hit.get("webformatURL")
    if not url:
        raise RuntimeError(f"pixabay: hit lacks usable sizes for {query!r}")
    last_exc = None
    for attempt in range(6):
        try:
            img = requests.get(url, timeout=60)
            img.raise_for_status()
            cached.write_bytes(img.content)
            return cached
        except Exception as exc:
            last_exc = exc
            time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"pixabay download failed for {query!r}: {last_exc}")


def tts(text: str, out_path: Path, voice: str = "en-KE-ChilembaNeural") -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{text}|{voice}".encode()).hexdigest()[:10]
    marker = out_path.with_suffix(".hash")
    if out_path.exists() and marker.exists() and marker.read_text() == digest:
        return out_path
    import asyncio
    import edge_tts

    async def run():
        parts = [s.strip() for s in text.split("||") if s.strip()]
        if len(parts) == 1:
            await edge_tts.Communicate(text, voice=voice).save(str(out_path))
            return
        # paced narration: synthesize segments, join with silence gaps
        tmp_parts = []
        for i, part in enumerate(parts):
            pp = out_path.with_suffix(f".part{i}.mp3")
            await edge_tts.Communicate(part, voice=voice).save(str(pp))
            tmp_parts.append(pp)
        sil = out_path.with_suffix(".sil.mp3")
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", "0.55", "-q:a", "9", str(sil)], check=True, capture_output=True)
        inputs, filt = [], []
        for i, pp in enumerate(tmp_parts):
            inputs += ["-i", str(pp)]
            if i < len(tmp_parts) - 1:
                inputs += ["-i", str(sil)]
        n = len(tmp_parts) * 2 - 1
        filt = "".join(f"[{i}:a]" for i in range(n)) + f"concat=n={n}:v=0:a=1[out]"
        subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", filt, "-map", "[out]",
                        str(out_path)], check=True, capture_output=True)
        for pp in tmp_parts:
            pp.unlink(missing_ok=True)
        sil.unlink(missing_ok=True)
    for attempt in range(8):
        try:
            asyncio.run(run())
            marker.write_text(digest)
            return out_path
        except Exception:
            time.sleep(min(10 * (attempt + 1), 45))
    raise RuntimeError(f"tts failed: {out_path}")


def draw_text_fit(draw, pos, text, max_w, max_h, start_size, fill, bold, spacing=8, dry=False):
    x, y = pos
    size = start_size
    while size > 16:
        fnt = font(size, bold)
        lines = []
        for raw in text.split("|"):
            words = raw.split()
            line = ""
            for word in words:
                trial = f"{line} {word}".strip()
                if draw.textlength(trial, font=fnt) <= max_w:
                    line = trial
                else:
                    lines.append(line)
                    line = word
            lines.append(line)
        total_h = len(lines) * (size + spacing)
        if total_h <= max_h:
            y0 = y
            for ln in lines:
                if not dry:
                    draw.text((x, y), ln, font=fnt, fill=fill)
                y += size + spacing
            return y - y0
        size -= 2
    fnt = font(size, bold)
    for ln in text.split("|"):
        draw.text((x, y), ln, font=fnt, fill=fill)
        y += size + spacing


def paste_cover(img: Image.Image, photo: Image.Image, box):
    """Paste photo covering the box (center-crop), no upscaling beyond need."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    scale = max(bw / photo.width, bh / photo.height)
    resized = photo.resize((int(photo.width * scale) + 1, int(photo.height * scale) + 1), Image.LANCZOS)
    ox = (resized.width - bw) // 2
    oy = (resized.height - bh) // 2
    img.paste(resized.crop((ox, oy, ox + bw, oy + bh)), (x0, y0))


def paste_contain(img: Image.Image, photo: Image.Image, box, bg="white"):
    """Paste photo contained in box on a solid card (for paper diagrams)."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    scale = min(bw / photo.width, bh / photo.height)
    resized = photo.resize((int(photo.width * scale), int(photo.height * scale)), Image.LANCZOS)
    draw = ImageDraw.Draw(img)
    pad = 26
    px = x0 + (bw - resized.width) // 2
    py = y0 + (bh - resized.height) // 2
    draw.rounded_rectangle((px - pad, py - pad, px + resized.width + pad, py + resized.height + pad), radius=26, fill=bg)
    img.paste(resized, (px, py), resized if resized.mode == "RGBA" else None)


def render_beat_frame(beat: dict, visual_path: Path | None, out_path: Path, root: Path) -> Path:
    img = Image.new("RGB", (W, H), NAVY)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 12), fill=GREEN)
    # subtle decoration
    draw.ellipse((W - 260, -160, W + 160, 260), fill=NAVY_2)

    overlay = beat.get("overlay", {})
    visual = beat["visual"]
    okind = overlay.get("kind")
    # crop-centric layouts: question screenshots get most of the frame
    if okind == "read":
        left_box = (60, 110, 1500, 930)
    elif okind == "attempt":
        left_box = (60, 110, 1500, 755)
    elif okind == "answer":
        left_box = (60, 130, 1120, 920)
    else:
        left_box = (60, 130, 1090, 920)
    right_x = 1140

    if visual["kind"] in ("image", "pair") or visual_path:
        if visual["kind"] == "pair":
            paths = [root / p for p in visual["paths"]]
            half = (left_box[2] - left_box[0] - 30) // 2
            paste_contain(img, Image.open(paths[0]).convert("RGB"), (left_box[0], left_box[1], left_box[0] + half, left_box[3]))
            paste_contain(img, Image.open(paths[1]).convert("RGB"), (left_box[0] + half + 30, left_box[1], left_box[2], left_box[3]))
        elif visual["kind"] == "image":
            paste_contain(img, Image.open(root / visual["path"]).convert("RGB"), left_box)
        else:
            paste_cover(img, Image.open(visual_path).convert("RGB"), left_box)
    elif visual_path:
        paste_cover(img, Image.open(visual_path).convert("RGB"), left_box)

    kind = overlay.get("kind")

    def qcard(box, qtext, tag, marks, scale=1.0):
        """Recreated-question card: big styled text, tag + marks chip."""
        x0, y0, x1, y1 = box
        draw.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(245, 247, 250))
        draw.rounded_rectangle((x0, y0, x0 + 16, y1), radius=8, fill=AMBER)
        used = draw_text_fit(draw, (x0 + 52, y0 + 44), qtext, x1 - x0 - 110, y1 - y0 - 150,
                             int(46 * scale), (15, 23, 42), True, 16, dry=True) or 120
        ty = y0 + max(36, (y1 - y0 - used) // 2 - 20)
        draw_text_fit(draw, (x0 + 52, ty), qtext, x1 - x0 - 110, y1 - y0 - 150,
                      int(46 * scale), (15, 23, 42), True, 16)
        if marks:
            mw = 130 + len(str(marks)) * 8
            draw.rounded_rectangle((x1 - mw - 26, y1 - 74, x1 - 26, y1 - 22), radius=12, fill=NAVY)
            draw.text((x1 - mw - 6, y1 - 62), str(marks), font=font(26, True), fill=AMBER)

    if kind == "qread":
        qcard((60, 130, W - 60, 900), overlay["question"], overlay["tag"], overlay.get("marks"))
        draw.rounded_rectangle((1520, 930 - 90, W - 60, 930), radius=18, fill=CARD)
        draw.text((1545, 930 - 68), overlay["tag"], font=font(28, True), fill=AMBER)
    elif kind == "qattempt":
        qcard((60, 110, W - 60, 740), overlay["question"], overlay["tag"], overlay.get("marks"))
        draw.rounded_rectangle((90, 790, W - 90, 930), radius=24, fill=AMBER)
        draw.text((130, 815), overlay.get("banner", "YOUR TURN - pause and write your answer"), font=font(38, True), fill=NAVY)
        draw.text((130, 872), overlay.get("sub", "Countdown starts now - no skipping ahead!"), font=font(28, False), fill=NAVY)
    elif kind == "qcount":
        qcard((60, 110, W - 60, 620), overlay["question"], overlay["tag"], overlay.get("marks"), scale=0.85)
        num = overlay["number"]
        big = font(190, True)
        label = str(num) if num else "GO"
        if num:
            big = font(190, True)
        else:
            big = font(120, True)
        cx, cy = W // 2, 770
        tw = draw.textlength(label, font=big)
        fillc = AMBER if num else GREEN_BRIGHT
        draw.ellipse((cx - 150, cy - 150, cx + 150, cy + 150), fill=fillc)
        draw.ellipse((cx - 150, cy - 150, cx + 150, cy + 150), outline=WHITE, width=8)
        draw.text((cx - tw / 2, cy - 105 if num else cy - 70), label, font=big, fill=NAVY)
        if num:
            draw.text((cx - 120, cy + 165), "seconds left", font=font(30, True), fill=MUTED)
    elif kind == "qanswer":
        qcard((60, 130, 1120, 920), overlay["question"], overlay["tag"], overlay.get("marks"), scale=0.8)
        draw.rounded_rectangle((right_x, 150, W - 60, 920), radius=26, fill=GREEN)
        draw.text((right_x + 30, 182), overlay.get("title", "ANSWER"), font=font(34, True), fill=NAVY)
        y = 262
        for line in overlay["lines"]:
            draw_text_fit(draw, (right_x + 34, y), line, 640, 130, 30, NAVY, True, 8)
            y += 118
    elif kind == "hook":
        # big question tag + teaser on the right, pixabay visual on the left
        draw.rounded_rectangle((right_x, 200, W - 60, 330), radius=22, fill=GREEN)
        draw.text((right_x + 28, 232), overlay["tag"], font=font(44, True), fill=NAVY)
        draw_text_fit(draw, (right_x, 400), overlay["teaser"], 700, 380, 40, WHITE, True, 12)
        draw.rounded_rectangle((right_x, 810, right_x + 430, 880), radius=16, fill=CARD)
        draw.text((right_x + 22, 828), "GRADE 8 INTEGRATED SCIENCE", font=font(22, True), fill=MUTED)
    elif kind == "read":
        # question screenshot dominates; small tag bottom-right
        draw.rounded_rectangle((1520, 840, W - 60, 930), radius=18, fill=CARD)
        draw.text((1545, 862), overlay["tag"], font=font(30, True), fill=AMBER)
    elif kind == "attempt":
        # screenshot + amber pause banner across the bottom of the crop
        draw.rounded_rectangle((90, 770, 1470, 910), radius=24, fill=AMBER)
        draw.text((130, 795), overlay.get("banner", "YOUR TURN - pause and write your answer"), font=font(38, True), fill=NAVY)
        draw.text((130, 852), overlay.get("sub", "Answers come next - no skipping ahead!"), font=font(28, False), fill=NAVY)
        draw.rounded_rectangle((1520, 840, W - 60, 930), radius=18, fill=CARD)
        draw.text((1545, 862), overlay["tag"], font=font(30, True), fill=AMBER)
    elif kind == "answer":
        # crop left + green answer card right
        draw.rounded_rectangle((right_x, 150, W - 60, 920), radius=26, fill=GREEN)
        draw.text((right_x + 30, 182), overlay.get("title", "ANSWER"), font=font(34, True), fill=NAVY)
        y = 262
        for line in overlay["lines"]:
            used = draw_text_fit(draw, (right_x + 34, y), line, 640, 130, 30, NAVY, True, 8)
            y += 118
    elif kind == "title":
        y = 260
        for i, line in enumerate(overlay["lines"]):
            size = 64 if i == 0 else 42
            color = GREEN_BRIGHT if i == 0 else WHITE
            draw_text_fit(draw, (right_x, y), line, 700, 200, size, color, True, 10)
            y += 150 if i == 0 else 90
        chip = overlay.get("chip")
        if chip:
            draw.rounded_rectangle((right_x, y + 30, right_x + 520, y + 110), radius=24, fill=GREEN)
            draw.text((right_x + 30, y + 52), chip, font=font(30, True), fill=NAVY)
    elif kind == "compare":
        top, bot = 150, 920
        mid = (top + bot) // 2 - 10
        for (y0, y1, key) in ((top, mid, "left"), (mid + 20, bot, "right")):
            draw.rounded_rectangle((right_x, y0, W - 60, y1), radius=24, fill=CARD)
            draw.text((right_x + 28, y0 + 22), overlay[f"{key}_title"], font=font(30, True), fill=AMBER)
            draw_text_fit(draw, (right_x + 28, y0 + 80), overlay[key], 640, y1 - y0 - 100, 30, WHITE, False, 8)
    elif kind in ("list", "fact"):
        draw.rounded_rectangle((right_x, 150, W - 60, 920), radius=26, fill=CARD)
        draw.rectangle((right_x, 150, right_x + 14, 920), fill=GREEN)
        draw.text((right_x + 34, 180), overlay.get("title", ""), font=font(31, True), fill=AMBER)
        y = 250
        for line in overlay["lines"]:
            draw.ellipse((right_x + 36, y + 12, right_x + 52, y + 28), fill=GREEN_BRIGHT)
            used = draw_text_fit(draw, (right_x + 76, y), line, 610, 120, 30, WHITE, True, 6)
            y += 108
    elif kind == "equation":
        draw.rounded_rectangle((right_x, 260, W - 60, 800), radius=26, fill=CARD)
        y = 330
        for i, line in enumerate(overlay["lines"]):
            color = AMBER if i == 0 else (GREEN_BRIGHT if i == 1 else MUTED)
            size = 32 if i < 2 else 26
            draw_text_fit(draw, (right_x + 34, y), line, 640, 130, size, color, i < 2, 8)
            y += 150
    elif kind == "table":
        draw.text((right_x, 150), overlay["title"], font=font(30, True), fill=AMBER)
        y = 215
        widths = [210, 220, 300]
        x_positions = [right_x, right_x + widths[0], right_x + widths[0] + widths[1]]
        for cx, wdt, htext in zip(x_positions, widths, overlay["headers"]):
            draw.rounded_rectangle((cx, y, cx + wdt - 8, y + 58), radius=10, fill=GREEN)
            draw.text((cx + 12, y + 14), htext, font=font(22, True), fill=NAVY)
        y += 66
        for row in overlay["rows"]:
            for cx, wdt, cell in zip(x_positions, widths, row):
                draw.rounded_rectangle((cx, y, cx + wdt - 8, y + 66), radius=10, fill=CARD)
                draw_text_fit(draw, (cx + 12, y + 10), cell, wdt - 30, 48, 20, WHITE, False, 2)
            y += 76
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=94)
    return out_path


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def encode_beat(frame: Path, audio: Path, out_path: Path) -> Path:
    """Static composite + slow zoom for motion; duration follows narration."""
    dur = ffprobe_duration(audio) + 0.35
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(frame), "-i", str(audio),
        "-vf", "scale=1920:1080,zoompan=z='min(1+0.0008*in\,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-ar", "24000", "-ac", "1", "-af", "apad", "-shortest", "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out_path),
    ], check=True, capture_output=True)
    return out_path


def build(script_path: Path, root: Path, out_path: Path) -> dict:
    script = json.loads(script_path.read_text())
    work = script_path.parent
    frames_d = work / "frames"
    audio_d = work / "audio"
    clips_d = work / "clips"
    cache_d = work / "pixabay_cache"

    clips = []
    for idx, beat in enumerate(script["beats"], start=1):
        visual_path = None
        if beat["visual"]["kind"] == "pixabay":
            visual_path = fetch_pixabay_image(beat["visual"]["query"], cache_d)
        frame = render_beat_frame(beat, visual_path, frames_d / f"{idx:02d}-{beat['id']}.png", root)
        if "sfx" in beat:
            audio = (root / beat["sfx"]).resolve()
        else:
            audio = tts(beat["narration"], audio_d / f"{idx:02d}-{beat['id']}.mp3")
        clip_path = clips_d / f"{idx:02d}-{beat['id']}.mp4"
        if not clip_path.exists():
            encode_beat(frame, audio, clip_path)
        clips.append(clip_path)
        print(f"beat {idx}/{len(script['beats'])} done: {beat['id']}", flush=True)

    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    temp = work / "walkthrough-nocaptions.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-video_track_timescale", "30", str(temp),
    ], check=True, capture_output=True)

    # sentence-level captions timed proportionally within each beat
    def srt_ts(sec: float) -> str:
        h = int(sec // 3600); m = int((sec % 3600) // 60); s = sec % 60
        return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")

    entries = []
    cursor = 0.0
    for idx, beat in enumerate(script["beats"], start=1):
        if "sfx" in beat:
            audio = (root / beat["sfx"]).resolve()
        else:
            audio = audio_d / f"{idx:02d}-{beat['id']}.mp3"
        dur = ffprobe_duration(audio) + 0.35
        if "sfx" in beat:
            cursor += dur
            continue
        clean = re.sub(r"\s*\|\|\s*", " ", beat["narration"])
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
        total_words = sum(len(s.split()) for s in sentences) or 1
        t = cursor
        for s in sentences:
            share = len(s.split()) / total_words
            seg = max(dur * share, 1.2)
            entries.append((t, min(t + seg, cursor + dur - 0.15), s))
            t += seg
        cursor += dur

    srt = work / "captions.srt"
    srt.write_text("".join(
        f"{i}\n{srt_ts(a)} --> {srt_ts(b)}\n{text}\n\n" for i, (a, b, text) in enumerate(entries, start=1)
    ))
    subprocess.run([
        "ffmpeg", "-y", "-i", str(temp),
        "-vf", f"subtitles={srt}:force_style='FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BorderStyle=3,Outline=1,Shadow=0,MarginV=28,Alignment=2'",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path),
    ], check=True, capture_output=True)
    return {"video": out_path, "beats": len(clips)}
