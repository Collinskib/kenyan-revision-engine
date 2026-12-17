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


def fetch_pixabay_image(query: str, cache_dir: Path, min_width: int = 1280, hit_index: int = 0) -> Path:
    """Download a size-appropriate image: the smallest rendition that covers the
    placement (~1100px wide half-screen panel), never the maximum quality.
    hit_index lets a reviewed contact-sheet pick a non-first result deterministically."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{query}|hit{hit_index}".encode()).hexdigest()[:12]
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
    hit = hits[min(hit_index, len(hits) - 1)]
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


def fetch_pixabay_video(query: str, cache_dir: Path, hit_index: int = 0) -> tuple[Path, Path]:
    """Download the smallest Pixabay video rendition that covers the half-screen
    placement (~1030px wide), plus its thumbnail for pre-render verification."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"video:{query}|hit{hit_index}".encode()).hexdigest()[:12]
    cached = cache_dir / f"{key}.mp4"
    thumb = cache_dir / f"{key}.jpg"
    if cached.exists() and thumb.exists():
        return cached, thumb
    resp = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": pixabay_key(), "q": query, "per_page": 5, "safesearch": "true"},
        timeout=30,
    )
    resp.raise_for_status()
    hits = resp.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"pixabay video: no hits for {query!r}")
    hit = hits[min(hit_index, len(hits) - 1)]
    renditions = hit.get("videos", {})
    # tiny is commonly 1280px and is enough for the ~1030px visual panel; choose
    # the smallest rendition at or above that width, otherwise the largest available.
    choices = [r for r in renditions.values() if r.get("url") and r.get("width")]
    if not choices:
        raise RuntimeError(f"pixabay video: hit lacks renditions for {query!r}")
    covering = [r for r in choices if r["width"] >= 1030]
    chosen = min(covering, key=lambda r: r["width"]) if covering else max(choices, key=lambda r: r["width"])
    last_exc = None
    for attempt in range(6):
        try:
            vid = requests.get(chosen["url"], timeout=90)
            vid.raise_for_status()
            cached.write_bytes(vid.content)
            if chosen.get("thumbnail"):
                th = requests.get(chosen["thumbnail"], timeout=60)
                th.raise_for_status()
                thumb.write_bytes(th.content)
            else:
                thumb.write_bytes(b"")
            return cached, thumb
        except Exception as exc:
            last_exc = exc
            time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"pixabay video download failed for {query!r}: {last_exc}")


def tts(text: str, out_path: Path, voice: str = "en-KE-ChilembaNeural") -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{text}|{voice}".encode()).hexdigest()[:10]
    marker = out_path.with_suffix(".hash")
    if out_path.exists() and marker.exists() and marker.read_text() == digest:
        return out_path
    # Beat filenames include their sequence number, so inserting a checkpoint can
    # otherwise orphan perfectly valid narration. Reuse any sibling clip with the
    # same content hash before paying the TTS cost again.
    for old_marker in out_path.parent.glob("*.hash"):
        try:
            if old_marker.read_text() == digest:
                old_audio = old_marker.with_suffix(".mp3")
                if old_audio.exists() and old_audio.stat().st_size > 0:
                    import shutil
                    shutil.copy2(old_audio, out_path)
                    marker.write_text(digest)
                    return out_path
        except Exception:
            pass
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

    def qcard(box, qtext, tag, marks, scale=1.0, image_path=None):
        """Recreated-question card: big styled text, tag + marks chip, optional diagram image."""
        x0, y0, x1, y1 = box
        draw.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(245, 247, 250))
        draw.rounded_rectangle((x0, y0, x0 + 16, y1), radius=8, fill=AMBER)
        text_w = x1 - x0 - 110
        text_h = y1 - y0 - 150
        below_img = None
        if image_path:
            try:
                diag = Image.open(image_path).convert("RGB")
                wide = diag.width / diag.height > 1.6
                if wide:
                    # wide diagrams (tables): text above, image below spanning the card
                    img_w = int((x1 - x0) * 0.78)
                    scale_img = img_w / diag.width
                    diag = diag.resize((img_w, int(diag.height * scale_img)), Image.LANCZOS)
                    max_h = int((y1 - y0) * 0.52)
                    if diag.height > max_h:
                        scale_img = max_h / diag.height
                        diag = diag.resize((int(diag.width * scale_img), max_h), Image.LANCZOS)
                    below_img = diag
                    text_h = int((y1 - y0) * 0.42)
                else:
                    img_w = int((x1 - x0) * 0.34)
                    scale_img = img_w / diag.width
                    diag = diag.resize((img_w, int(diag.height * scale_img)), Image.LANCZOS)
                    max_h = y1 - y0 - 100
                    if diag.height > max_h:
                        scale_img = max_h / diag.height
                        diag = diag.resize((int(diag.width * scale_img), max_h), Image.LANCZOS)
                    ix = x1 - diag.width - 40
                    iy = y0 + (y1 - y0 - diag.height) // 2
                    draw.rectangle((ix - 8, iy - 8, ix + diag.width + 8, iy + diag.height + 8), fill=(255, 255, 255), outline=AMBER, width=4)
                    img.paste(diag, (ix, iy))
                    text_w = ix - x0 - 90
            except Exception:
                pass
        used = draw_text_fit(draw, (x0 + 52, y0 + 44), qtext, text_w, text_h,
                             int(46 * scale), (15, 23, 42), True, 16, dry=True) or 120
        if below_img is not None:
            ty = y0 + 36
            draw_text_fit(draw, (x0 + 52, ty), qtext, text_w, text_h,
                          int(40 * scale), (15, 23, 42), True, 16)
            iy = y1 - below_img.height - 34
            ix = x0 + (x1 - x0 - below_img.width) // 2
            draw.rectangle((ix - 8, iy - 8, ix + below_img.width + 8, iy + below_img.height + 8), fill=(255, 255, 255), outline=AMBER, width=4)
            img.paste(below_img, (ix, iy))
        else:
            ty = y0 + max(36, (y1 - y0 - used) // 2 - 20)
            draw_text_fit(draw, (x0 + 52, ty), qtext, text_w, text_h,
                          int(46 * scale), (15, 23, 42), True, 16)
        if marks:
            mw = 130 + len(str(marks)) * 8
            draw.rounded_rectangle((x1 - mw - 26, y1 - 74, x1 - 26, y1 - 22), radius=12, fill=NAVY)
            draw.text((x1 - mw - 6, y1 - 62), str(marks), font=font(26, True), fill=AMBER)

    if kind == "qread":
        qcard((60, 130, W - 60, 900), overlay["question"], overlay["tag"], overlay.get("marks"), image_path=overlay.get("image"))
        draw.rounded_rectangle((1520, 930 - 90, W - 60, 930), radius=18, fill=CARD)
        draw.text((1545, 930 - 68), overlay["tag"], font=font(28, True), fill=AMBER)
    elif kind == "qattempt":
        qcard((60, 110, W - 60, 740), overlay["question"], overlay["tag"], overlay.get("marks"), image_path=overlay.get("image"))
        draw.rounded_rectangle((90, 790, W - 90, 930), radius=24, fill=AMBER)
        draw.text((130, 815), overlay.get("banner", "YOUR TURN - pause and write your answer"), font=font(38, True), fill=NAVY)
        draw.text((130, 872), overlay.get("sub", "Countdown starts now - no skipping ahead!"), font=font(28, False), fill=NAVY)
    elif kind == "qcount":
        qcard((60, 110, W - 60, 620), overlay["question"], overlay["tag"], overlay.get("marks"), scale=0.85, image_path=overlay.get("image"))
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
            draw.text((cx - 82, cy + 104), "seconds left", font=font(22, True), fill=NAVY)
        # Five-segment draining timer: full at 5, nearly empty at 1, green on GO.
        seg_w, gap, by = 96, 12, 934
        total_w = seg_w * 5 + gap * 4
        sx = cx - total_w // 2
        for seg in range(5):
            active = (seg < num) if num else True
            color = GREEN_BRIGHT if not num else (AMBER if active else CARD)
            draw.rounded_rectangle((sx + seg * (seg_w + gap), by, sx + seg * (seg_w + gap) + seg_w, by + 10),
                                   radius=5, fill=color)
        if overlay.get("pause_note"):
            note = overlay["pause_note"]
            nf = font(24, True)
            nw = draw.textlength(note, font=nf) + 42
            draw.rounded_rectangle((W - 60 - nw, 38, W - 60, 88), radius=14, fill=CARD)
            draw.text((W - 60 - nw + 21, 52), note, font=nf, fill=AMBER)
    elif kind == "qanswer":
        qcard((60, 130, 1120, 920), overlay["question"], overlay["tag"], overlay.get("marks"), scale=0.8, image_path=overlay.get("image"))
        draw.rounded_rectangle((right_x, 150, W - 60, 920), radius=26, fill=GREEN)
        draw.text((right_x + 30, 182), overlay.get("title", "ANSWER"), font=font(34, True), fill=NAVY)
        lines = overlay["lines"]
        badge = re.match(r"^([A-D])\.\s", lines[0]) if lines else None
        if badge:
            bx0, by0, bx1, by1 = right_x + 568, 164, right_x + 668, 264
            draw.ellipse((bx0, by0, bx1, by1), fill=NAVY, outline=WHITE, width=5)
            bt = badge.group(1)
            bf = font(54, True)
            draw.text(((bx0 + bx1) / 2 - draw.textlength(bt, font=bf) / 2, by0 + 18), bt, font=bf, fill=GREEN_BRIGHT)
        step = min(118, (920 - 262 - 30) // max(len(lines), 1))
        y = 262
        for line in lines:
            draw_text_fit(draw, (right_x + 34, y), line, 640, step - 6, 30, NAVY, True, 8)
            y += step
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
    elif kind == "milestone":
        # Full-screen progress checkpoint: a score challenge rather than dead air.
        draw.rounded_rectangle((180, 210, W - 180, 850), radius=34, fill=CARD)
        draw.rectangle((180, 210, 198, 850), fill=GREEN)
        title = overlay.get("title", "CHECKPOINT")
        sub = overlay.get("sub", "")
        tf = font(68, True)
        draw.text((W / 2 - draw.textlength(title, font=tf) / 2, 285), title, font=tf, fill=AMBER)
        sf = font(38, False)
        draw.text((W / 2 - draw.textlength(sub, font=sf) / 2, 390), sub, font=sf, fill=WHITE)
        completed = int(overlay.get("completed", 0)); total = int(overlay.get("total", 1)) or 1
        bx0, bx1, by = 330, W - 330, 540
        draw.rounded_rectangle((bx0, by, bx1, by + 42), radius=21, fill=NAVY)
        fillw = int((bx1 - bx0) * completed / total)
        draw.rounded_rectangle((bx0, by, bx0 + fillw, by + 42), radius=21, fill=GREEN_BRIGHT)
        label = f"{completed}/{total} questions complete"
        lf = font(31, True)
        draw.text((W / 2 - draw.textlength(label, font=lf) / 2, by + 68), label, font=lf, fill=MUTED)
        draw.text((W / 2 - draw.textlength("KEEP YOUR STREAK ALIVE", font=font(30, True)) / 2, 705),
                  "KEEP YOUR STREAK ALIVE", font=font(30, True), fill=GREEN_BRIGHT)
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


def beat_cache_digest(beat: dict, voice: str) -> str:
    renderer_digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
    payload = json.dumps({"beat": beat, "voice": voice, "renderer": renderer_digest}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:20]


def clip_cache_sidecar(clip_path: Path) -> Path:
    return clip_path.with_name(clip_path.name + ".contenthash")


def clip_cache_valid(clip_path: Path, beat: dict, voice: str) -> bool:
    if not clip_path.exists():
        return False
    sidecar = clip_cache_sidecar(clip_path)
    if sidecar.exists():
        return sidecar.read_text().strip() == beat_cache_digest(beat, voice)
    # Legacy clips predate content-aware clip caching. Treat them as valid so
    # existing productions remain reusable; new encodes write sidecars.
    return True


def write_clip_cache(clip_path: Path, beat: dict, voice: str) -> None:
    clip_cache_sidecar(clip_path).write_text(beat_cache_digest(beat, voice))


CAPTION_STYLE = "FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BorderStyle=3,Outline=1,Shadow=0,MarginV=28,Alignment=2"


def split_caption_piece(piece: str, max_words: int = 9) -> list[str]:
    words = piece.split()
    if len(words) <= max_words:
        return [piece]
    count = (len(words) + max_words - 1) // max_words
    target = (len(words) + count - 1) // count
    return [" ".join(words[i:i + target]) for i in range(0, len(words), target)]


def caption_units(narration: str) -> list[str]:
    clean = re.sub(r"\s*\|\|\s*", " ", narration)
    # protect option letters ("A. text") so they don't fragment captions
    clean = re.sub(r"\b([A-Da-d])\.(?=\s)", lambda m: m.group(1) + "\u2024", clean)
    sentences = [s.strip().replace("\u2024", ".") for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    units = []
    for sentence in sentences:
        parts = [p.strip() for p in re.split(r"(?=\bExam tip:|\b[a-d]\)\s+)", sentence) if p.strip()]
        for part in parts:
            units.extend(split_caption_piece(part))
    return units


def caption_entries_for_duration(narration: str, duration: float) -> list[tuple[float, float, str]]:
    units = caption_units(narration)
    total_words = sum(len(s.split()) for s in units) or 1
    entries = []
    t = 0.0
    for text in units:
        share = len(text.split()) / total_words
        seg = duration * share
        end = min(t + seg, duration - 0.05)
        if end > t + 0.15:
            entries.append((t, end, text))
        t += seg
    return entries


def srt_timestamp(sec: float) -> str:
    h = int(sec // 3600); m = int((sec % 3600) // 60); s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def write_srt(entries: list[tuple[float, float, str]], out_path: Path, offset: float = 0.0) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(
        f"{i}\n{srt_timestamp(offset + a)} --> {srt_timestamp(offset + b)}\n{text}\n\n"
        for i, (a, b, text) in enumerate(entries, start=1)
    ))
    return out_path


def write_beat_captions(beat: dict, duration: float, out_path: Path) -> Path | None:
    if "sfx" in beat or not beat.get("narration"):
        return None
    entries = caption_entries_for_duration(beat["narration"], duration)
    if not entries:
        return None
    return write_srt(entries, out_path)


def beat_target_duration(audio: Path) -> float:
    is_sfx = audio.name in ("tick-1s.mp3", "go.mp3", "ding.mp3")
    return ffprobe_duration(audio) + (0.08 if is_sfx else 0.35)


def encode_beat(frame: Path, audio: Path, out_path: Path, visual_video: Path | None = None,
                video_box=(60, 130, 1090, 920), mix_sfx: Path | None = None,
                caption_srt: Path | None = None) -> Path:
    """Encode one beat; duration follows narration. Static frames get a slow zoom,
    Pixabay video visuals play inside the visual panel, and short interface SFX
    can be ducked underneath narration without replacing it."""
    dur = beat_target_duration(audio)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".tmp.mp4")

    cmd = ["ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(frame), "-i", str(audio)]
    if visual_video:
        cmd += ["-stream_loop", "-1", "-i", str(visual_video)]
    if mix_sfx:
        cmd += ["-i", str(mix_sfx)]

    filters = []
    if visual_video:
        x0, y0, x1, y1 = video_box
        bw, bh = x1 - x0, y1 - y0
        filters.append(f"[2:v]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},fps=30,format=yuv420p[vv]")
        filters.append(f"[0:v][vv]overlay={x0}:{y0}:shortest=1[v0]")
    else:
        filters.append(r"[0:v]scale=1920:1080,zoompan=z='min(1+0.0008*in\,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30[v0]")
    video_label = "v0"
    if caption_srt:
        # Captions are burned into each short beat. The final assembly can then
        # stream-copy the uniformly encoded clips instead of re-encoding the whole
        # long-form video a second time.
        caption_path = str(caption_srt).replace("\\", "/").replace(":", "\\:")
        filters.append(f"[v0]subtitles='{caption_path}':force_style='{CAPTION_STYLE}'[v]")
        video_label = "v"

    if mix_sfx:
        sfx_index = 3 if visual_video else 2
        filters.append("[1:a]aresample=24000,aformat=channel_layouts=mono[a0]")
        filters.append(f"[{sfx_index}:a]aresample=24000,aformat=channel_layouts=mono,volume=0.15[sfxmix]")
        filters.append("[a0][sfxmix]amix=inputs=2:duration=first:dropout_transition=0,apad[a]")
    else:
        filters.append("[1:a]aresample=24000,apad[a]")

    cmd += [
        "-filter_complex", ";".join(filters), "-map", f"[{video_label}]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-ar", "24000", "-ac", "1", "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}", "-movflags", "+faststart", str(tmp),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    tmp.replace(out_path)
    return out_path


def build(script_path: Path, root: Path, out_path: Path) -> dict:
    script = json.loads(script_path.read_text())
    work = script_path.parent
    frames_d = work / "frames"
    audio_d = work / "audio"
    clips_d = work / "clips"
    captions_d = work / "beat-captions"
    cache_d = work / "pixabay_cache"

    clips = []
    voice = script.get("voice", "en-KE-ChilembaNeural")
    for idx, beat in enumerate(script["beats"], start=1):
        clip_path = clips_d / f"{idx:02d}-{beat['id']}.mp4"
        if not clip_cache_valid(clip_path, beat, voice):
            visual_path = None
            visual_video = None
            if beat["visual"]["kind"] == "pixabay":
                visual_path = fetch_pixabay_image(beat["visual"]["query"], cache_d,
                                                   hit_index=beat["visual"].get("hit_index", 0))
            elif beat["visual"]["kind"] == "pixabay_video":
                visual_video, _thumb = fetch_pixabay_video(beat["visual"]["query"], cache_d,
                                                            hit_index=beat["visual"].get("hit_index", 0))
            frame = render_beat_frame(beat, visual_path, frames_d / f"{idx:02d}-{beat['id']}.png", root)
            if "sfx" in beat:
                audio = (root / beat["sfx"]).resolve()
            else:
                audio = tts(beat["narration"], audio_d / f"{idx:02d}-{beat['id']}.mp3",
                            voice=script.get("voice", "en-KE-ChilembaNeural"))
            mix_rel = beat.get("mix_sfx") or beat.get("overlay", {}).get("mix_sfx")
            mix = (root / mix_rel).resolve() if mix_rel else None
            caption_srt = write_beat_captions(
                beat, beat_target_duration(audio), captions_d / f"{idx:02d}-{beat['id']}.srt")
            encode_beat(frame, audio, clip_path, visual_video=visual_video, mix_sfx=mix, caption_srt=caption_srt)
            write_clip_cache(clip_path, beat, voice)
        clips.append(clip_path)
        print(f"beat {idx}/{len(script['beats'])} done: {beat['id']}", flush=True)

    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))

    # Write the global caption map for QA, chapters and scene-level analysis. The
    # video itself no longer needs a second full-length encode: matching captions
    # were burned into each beat before assembly.
    entries = []
    cursor = 0.0
    for idx, beat in enumerate(script["beats"], start=1):
        dur = ffprobe_duration(clips[idx - 1])
        if "sfx" not in beat:
            entries.extend((cursor + a, cursor + b, text) for a, b, text in caption_entries_for_duration(beat["narration"], dur))
        cursor += dur

    srt = work / "captions.srt"
    write_srt(entries, srt)
    tmp_out = out_path.with_suffix(".tmp.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c", "copy", "-movflags", "+faststart", str(tmp_out),
    ], check=True, capture_output=True)
    tmp_out.replace(out_path)

    # Persist the production/scene manifest immediately for real data/* productions.
    # Temporary smoke-test builds must never enter the learning database or experiment
    # groups. After upload, rerun tools/production_manifest.py so the production key is
    # linked to the YouTube ID.
    try:
        work.resolve().relative_to((root / "data").resolve())
    except ValueError:
        return {"video": out_path, "beats": len(clips)}
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("production_manifest", root / "tools" / "production_manifest.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.build(work, out_path)
    except Exception as exc:
        print(f"warning: production manifest capture failed: {exc}", flush=True)
    return {"video": out_path, "beats": len(clips)}
