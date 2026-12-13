from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W = 1920
H = 1080
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NAVY = "#071B2C"
NAVY_2 = "#0D2B45"
GREEN = "#35D399"
AMBER = "#FBBF24"
WHITE = "#F8FAFC"
MUTED = "#B7C4D1"
INK = "#102033"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REGULAR, size)


def wrap_line(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines = []
    current = words[0]
    for word in words[1:]:
        trial = current + " " + word
        if draw.textlength(trial, font=fnt) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def wrap_text(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> str:
    output = []
    for paragraph in text.split("\n"):
        output.extend(wrap_line(draw, paragraph.strip(), fnt, max_width))
    return "\n".join(output)


def draw_text_fit(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, max_width: int, max_height: int,
                  start_size: int, fill=WHITE, bold=False, line_spacing=10) -> tuple[ImageFont.FreeTypeFont, str]:
    size = start_size
    while size >= 24:
        fnt = font(size, bold)
        wrapped = wrap_text(draw, text, fnt, max_width)
        bbox = draw.multiline_textbbox(xy, wrapped, font=fnt, spacing=line_spacing)
        if bbox[2] - bbox[0] <= max_width and bbox[3] - bbox[1] <= max_height:
            draw.multiline_text(xy, wrapped, font=fnt, fill=fill, spacing=line_spacing)
            return fnt, wrapped
        size -= 2
    fnt = font(24, bold)
    wrapped = wrap_text(draw, text, fnt, max_width)
    draw.multiline_text(xy, wrapped, font=fnt, fill=fill, spacing=line_spacing)
    return fnt, wrapped


def base_slide() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), NAVY)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 14), fill=GREEN)
    draw.ellipse((1570, -260, 2070, 240), fill=NAVY_2)
    draw.ellipse((-180, 830, 300, 1310), fill=NAVY_2)
    draw.text((70, 995), "AI REVISION • KENYA", font=font(28, True), fill=MUTED)
    return img, draw


def header(draw: ImageDraw.ImageDraw, title: str, kicker: str = "GRADE 7 AGRICULTURE") -> None:
    draw.text((70, 58), kicker, font=font(26, True), fill=GREEN)
    draw.text((70, 96), title, font=font(56, True), fill=WHITE)


def paste_question_image(img: Image.Image, crop_path: Path, box: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = box
    crop = Image.open(crop_path).convert("RGB")
    max_w, max_h = x1 - x0, y1 - y0
    scale = min(max_w / crop.width, max_h / crop.height)
    new_size = (int(crop.width * scale), int(crop.height * scale))
    crop = crop.resize(new_size, Image.Resampling.LANCZOS)
    px = x0 + (max_w - crop.width) // 2
    py = y0 + (max_h - crop.height) // 2
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((px - 24, py - 24, px + crop.width + 24, py + crop.height + 24), radius=28, fill="#D7E1EA")
    draw.rounded_rectangle((px - 32, py - 32, px + crop.width + 32, py + crop.height + 32), radius=32, outline=GREEN, width=5)
    img.paste(crop, (px, py))


def make_slide(section: dict, crop_path: Path | None, out_path: Path) -> Path:
    img, draw = base_slide()
    kind = section["kind"]
    if kind == "hook":
        draw.text((70, 120), "ONE QUESTION.", font=font(82, True), fill=WHITE)
        draw.text((70, 215), "ONE CLEAR METHOD.", font=font(82, True), fill=GREEN)
        draw.rounded_rectangle((70, 365, 1040, 690), radius=34, fill=NAVY_2)
        draw_text_fit(draw, (115, 410), section["text"], 880, 230, 46, WHITE, False, 14)
        draw.text((70, 770), "GRADE 7 • AGRICULTURE • SOIL POLLUTION", font=font(34, True), fill=AMBER)
    elif kind == "question":
        header(draw, section.get("title", "Read the complete question"))
        if crop_path:
            paste_question_image(img, crop_path, (130, 210, 1790, 875))
        draw.text((130, 910), "Pause here if you want to attempt it first.", font=font(34, True), fill=AMBER)
    elif kind == "answer":
        header(draw, section["title"])
        answer_text = section["text"]
        draw.rounded_rectangle((110, 250, 1810, 760), radius=42, fill=GREEN)
        draw_text_fit(draw, (165, 320), answer_text, 1590, 340, 76, NAVY, True, 18)
        draw.text((110, 825), "Now let us prove it — not just memorize it.", font=font(38, True), fill=WHITE)
    elif kind in {"steps", "explain", "eliminate", "tip"}:
        header(draw, section["title"])
        color = AMBER if kind == "tip" else GREEN
        draw.rounded_rectangle((90, 210, 1830, 900), radius=34, fill="#102941")
        draw.rectangle((90, 210, 108, 900), fill=color)
        size = 48 if kind != "steps" else 43
        draw_text_fit(draw, (150, 260), section["text"], 1590, 580, size, WHITE, False, 15)
    else:
        header(draw, "Quick recap")
        draw.rounded_rectangle((130, 250, 1790, 720), radius=42, fill=NAVY_2)
        draw_text_fit(draw, (185, 315), section["text"], 1550, 320, 54, WHITE, True, 16)
        draw.text((130, 805), "Next: use the same elimination method on another question.", font=font(34, True), fill=AMBER)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    return out_path


def make_slides(sections: list[dict], crop_path: Path | None, out_dir: Path) -> list[Path]:
    paths = []
    for index, section in enumerate(sections, start=1):
        paths.append(make_slide(section, crop_path, out_dir / f"{index:02d}-{section['id']}.png"))
    return paths


def make_thumbnail(crop_path: Path, out_path: Path) -> Path:
    img = Image.new("RGB", (1280, 720), NAVY)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 1280, 10), fill=GREEN)
    draw.text((48, 42), "GRADE 7 AGRICULTURE", font=font(28, True), fill=GREEN)
    draw.text((48, 92), "SOIL POLLUTION", font=font(72, True), fill=WHITE)
    draw.text((48, 176), "Can you get this question right?", font=font(34), fill=MUTED)
    crop = Image.open(crop_path).convert("RGB")
    crop.thumbnail((1060, 330), Image.Resampling.LANCZOS)
    x = 110 + (1060 - crop.width) // 2
    y = 270 + (330 - crop.height) // 2
    draw.rounded_rectangle((x - 18, y - 18, x + crop.width + 18, y + crop.height + 18), radius=24, fill=WHITE)
    img.paste(crop, (x, y))
    draw.rounded_rectangle((48, 610, 410, 678), radius=24, fill=AMBER)
    draw.text((78, 626), "ANSWER + WHY", font=font(32, True), fill=NAVY)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    return out_path
