from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W = 1920
H = 1080
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NAVY = "#071B2C"
NAVY_2 = "#0D2B45"
CARD = "#102941"
GREEN = "#35D399"
GREEN_DARK = "#16855F"
AMBER = "#FBBF24"
WHITE = "#F8FAFC"
MUTED = "#B7C4D1"
RED = "#F87171"
SOIL = "#7C4A24"
LEAF = "#49B86B"
SKY = "#143853"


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


def draw_centered(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str,
                  fnt: ImageFont.FreeTypeFont, fill=WHITE) -> None:
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=fnt)
    x = x0 + ((x1 - x0) - (bbox[2] - bbox[0])) // 2
    y = y0 + ((y1 - y0) - (bbox[3] - bbox[1])) // 2 - bbox[1]
    draw.text((x, y), text, font=fnt, fill=fill)


def base_slide() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), NAVY)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 14), fill=GREEN)
    draw.ellipse((1570, -260, 2070, 240), fill=NAVY_2)
    draw.ellipse((-180, 830, 300, 1310), fill=NAVY_2)
    return img, draw


def header(draw: ImageDraw.ImageDraw, title: str, kicker: str = "GRADE 7 AGRICULTURE") -> None:
    draw.text((70, 58), kicker, font=font(26, True), fill=GREEN)
    draw.text((70, 96), title, font=font(56, True), fill=WHITE)


def annotated_crop(crop: Image.Image, correct_letter: str | None) -> Image.Image:
    if not correct_letter:
        return crop.convert("RGB")
    index = "ABCD".find(correct_letter.upper())
    if index < 0:
        return crop.convert("RGB")
    rgba = crop.convert("RGBA")
    overlay = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    line_h = int(crop.height * 0.135)
    y = int(crop.height * 0.365) + index * line_h
    od.rounded_rectangle((38, y, crop.width - 18, y + line_h - 5), radius=12, fill=(53, 211, 153, 90), outline=(22, 163, 109, 255), width=5)
    return Image.alpha_composite(rgba, overlay).convert("RGB")


def paste_question_image(img: Image.Image, crop_path: Path, box: tuple[int, int, int, int], correct_letter: str | None = None) -> None:
    x0, y0, x1, y1 = box
    crop = annotated_crop(Image.open(crop_path), correct_letter)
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
    return px, py, crop.width, crop.height


def draw_soil_illustration(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], emphasis: str = "concept") -> None:
    x0, y0, x1, y1 = box
    w = x1 - x0
    h = y1 - y0
    draw.rounded_rectangle(box, radius=30, fill=SKY)
    ground_y = y0 + int(h * 0.63)
    draw.rectangle((x0 + 24, ground_y, x1 - 24, y1 - 28), fill=SOIL)

    for px in (x0 + int(w * 0.46), x0 + int(w * 0.62), x0 + int(w * 0.78)):
        stem_top = ground_y - 88
        draw.line((px, ground_y, px, stem_top), fill=LEAF, width=9)
        draw.ellipse((px - 46, stem_top + 8, px - 5, stem_top + 42), fill=LEAF)
        draw.ellipse((px + 4, stem_top - 4, px + 48, stem_top + 31), fill=LEAF)

    bag_x = x0 + int(w * 0.12)
    bag_y = ground_y - 120

    if emphasis == "soil":
        # Stage 1: only the soil system and the build-up concept.
        for row in range(3):
            for col in range(6):
                dx = x0 + 95 + col * 82 + (row % 2) * 26
                dy = ground_y + 42 + row * 46
                draw.ellipse((dx, dy, dx + 13, dy + 13), fill=AMBER)
        draw.rectangle((x0 + 24, ground_y, x1 - 24, y1 - 28), outline=AMBER, width=8)
        draw.text((x0 + 38, y1 - 72), "build-up in the soil", font=font(24, True), fill=WHITE)
        return

    # Stage 2/3: fertilizer source.
    draw.rounded_rectangle((bag_x, bag_y, bag_x + 135, bag_y + 150), radius=16, fill=AMBER)
    draw.polygon([(bag_x, bag_y), (bag_x + 135, bag_y), (bag_x + 112, bag_y - 32), (bag_x + 22, bag_y - 32)], fill="#D99B12")
    draw_centered(draw, (bag_x + 8, bag_y + 32, bag_x + 127, bag_y + 108), "TOO\nMUCH", font(24, True), NAVY)
    for i in range(5):
        sx = bag_x + 140 + i * 22
        sy = bag_y + 112 + i * 4
        draw.ellipse((sx, sy, sx + 9, sy + 9), fill=AMBER)

    if emphasis == "fertilizer":
        # Stage 2: emphasize excess fertilizer and salts before water movement.
        draw.rounded_rectangle((bag_x - 14, bag_y - 42, bag_x + 150, bag_y + 165), radius=20, outline=AMBER, width=9)
        for row in range(2):
            for col in range(4):
                dx = bag_x + 178 + col * 58
                dy = ground_y + 35 + row * 52
                draw.ellipse((dx, dy, dx + 13, dy + 13), fill=AMBER)
        draw.text((x0 + 38, y1 - 72), "excess salts + nutrients", font=font(24, True), fill=WHITE)
        return

    # Stage 3/default: rain moves excess nutrients away as runoff.
    draw.arc((x0 + 35, y0 + 28, x0 + int(w * 0.58), ground_y + 20), 190, 350, fill="#8FD3FF", width=8)
    for dx in (0, 48, 96):
        cx = x0 + 105 + dx
        draw.line((cx, y0 + 105, cx - 24, y0 + 160), fill="#8FD3FF", width=7)
    line_color = AMBER if emphasis == "runoff" else RED
    line_width = 17 if emphasis == "runoff" else 10
    draw.line((bag_x + 160, ground_y - 20, x1 - 70, ground_y - 20), fill=line_color, width=line_width)
    draw.polygon([(x1 - 70, ground_y - 43), (x1 - 70, ground_y + 3), (x1 - 24, ground_y - 20)], fill=line_color)
    draw.rectangle((x1 - 52, ground_y + 28, x1 - 24, y1 - 28), fill="#2F80C1")
    draw.text((x0 + 38, y1 - 72), "excess nutrients + runoff", font=font(24, True), fill=WHITE)


def draw_tree(draw, box):
    x0, y0, x1, y1 = box
    ground = y0 + int((y1 - y0) * 0.78)
    cx = x0 + (x1 - x0) // 2
    draw.rectangle((x0 + 20, ground, x1 - 20, y1 - 24), fill=SOIL)
    draw.rectangle((cx - 18, ground - 150, cx + 18, ground), fill="#7A4A21")
    for dx, dy, r in ((-90, -230, 95), (90, -230, 95), (0, -310, 110)):
        draw.ellipse((cx + dx - r, ground + dy - r, cx + dx + r, ground + dy + r), fill=LEAF)
    sun_x, sun_y = x1 - 120, y0 + 90
    draw.ellipse((sun_x - 45, sun_y - 45, sun_x + 45, sun_y + 45), fill=AMBER)
    for angle in range(0, 360, 45):
        import math
        x_a = sun_x + int(62 * math.cos(math.radians(angle)))
        y_a = sun_y + int(62 * math.sin(math.radians(angle)))
        x_b = sun_x + int(82 * math.cos(math.radians(angle)))
        y_b = sun_y + int(82 * math.sin(math.radians(angle)))
        draw.line((x_a, y_a, x_b, y_b), fill=AMBER, width=6)


def draw_honey_jar(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    top = y0 + int((y1 - y0) * 0.22)
    bottom = y1 - 90
    jw = int((x1 - x0) * 0.42)
    draw.rounded_rectangle((cx - jw // 2, top, cx + jw // 2, bottom), radius=34, fill="#E8A919", outline=WHITE, width=6)
    draw.rectangle((cx - jw // 2 - 14, top - 44, cx + jw // 2 + 14, top), fill="#B46E0F")
    draw.rounded_rectangle((cx - jw // 2 - 22, top - 58, cx + jw // 2 + 22, top - 30), radius=10, fill="#8A5A12")
    for i, yy in enumerate(range(top + 70, bottom - 60, 70)):
        offset = 30 if i % 2 else 0
        draw.ellipse((cx - jw // 2 + 24 + offset, yy, cx - jw // 2 + 52 + offset, yy + 28), fill="#C98412")
    dip_x = cx + jw // 2 + 60
    draw.line((dip_x, top - 90, dip_x - 44, bottom - 120), fill="#8A5A12", width=14)
    for k in range(3):
        draw.ellipse((dip_x - 62 - k * 8, bottom - 132 - k * 16, dip_x - 16 + k * 8, bottom - 108 - k * 16), outline="#B46E0F", width=6)
    draw.text((x0 + 36, y1 - 72), "settling honey", font=font(24, True), fill=WHITE)


def draw_laundry(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    top = y0 + 100
    draw.polygon([(cx - 130, top + 60), (cx - 200, top + 140), (cx - 150, top + 200), (cx - 110, top + 160),
                  (cx - 110, top + 330), (cx + 110, top + 330), (cx + 110, top + 160), (cx + 150, top + 200),
                  (cx + 200, top + 140), (cx + 130, top + 60), (cx + 60, top), (cx - 60, top)], fill="#3E7CB1")
    draw.arc((cx - 60, top - 10, cx + 60, top + 70), 10, 170, fill=WHITE, width=8)
    for bx, by, br in ((cx - 200, top + 290, 34), (cx + 190, top + 250, 26), (cx + 150, top + 340, 20), (cx - 160, top + 120, 22)):
        draw.ellipse((bx - br, by - br, bx + br, by + br), outline="#BFE3F7", width=6)
    draw.text((x0 + 36, y1 - 72), "gentle wash", font=font(24, True), fill=WHITE)


def draw_cooking(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    top = y0 + 120
    draw.rounded_rectangle((cx - 190, top, cx + 190, top + 330), radius=24, fill="#46525E", outline=WHITE, width=6)
    draw.rounded_rectangle((cx - 155, top + 90, cx + 155, top + 285), radius=14, fill="#1B2530")
    draw.ellipse((cx - 70, top + 150, cx + 70, top + 250), fill="#C98038")
    draw.arc((cx - 90, top + 130, cx + 90, top + 270), 200, 340, fill="#E8A919", width=8)
    for k in range(4):
        kx = cx - 135 + k * 90
        draw.ellipse((kx - 16, top + 30, kx + 16, top + 62), fill=GREEN if k == 0 else "#232F3B", outline=WHITE, width=4)
    for sx in (cx - 60, cx + 40):
        draw.line((sx, top - 40, sx + 16, top - 4), fill="#BFE3F7", width=5)
    draw.text((x0 + 36, y1 - 72), "oven roasting", font=font(24, True), fill=WHITE)


def draw_terrace(draw, box):
    x0, y0, x1, y1 = box
    base = y1 - 60
    steps = 4
    step_w = (x1 - x0 - 80) // steps
    for i in range(steps):
        sx = x0 + 40 + i * step_w
        sy = base - i * 66
        draw.rectangle((sx, sy - 56, sx + step_w, sy), fill=SOIL, outline=GREEN, width=4)
        draw.rectangle((sx, sy - 66, sx + step_w, sy - 52), fill=LEAF)
    draw.line((x0 + 60, y0 + 90, x0 + 60 + step_w, y0 + 90), fill="#8FD3FF", width=8)
    draw.polygon([(x0 + 60 + step_w + 24, y0 + 90), (x0 + 60 + step_w - 8, y0 + 76), (x0 + 60 + step_w - 8, y0 + 104)], fill="#8FD3FF")
    draw.text((x0 + 36, y1 - 40), "steps slow the water", font=font(24, True), fill=WHITE)


def draw_water(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    py = y0 + int((y1 - y0) * 0.42)
    draw.ellipse((cx - 200, py, cx + 200, py + 190), fill="#2F80C1", outline="#8FD3FF", width=8)
    draw.ellipse((cx - 160, py + 30, cx + 160, py + 150), fill="#5FA8D3")
    for i in range(3):
        ax = x0 + 90 + i * 110
        ay = y0 + 90 + i * 30
        draw.line((ax, ay, ax + 120, ay + 44), fill="#8FD3FF", width=10)
        draw.polygon([(ax + 132, ay + 48), (ax + 102, ay + 22), (ax + 102, ay + 62)], fill="#8FD3FF")
    draw.text((x0 + 36, y1 - 60), "run-off collected", font=font(24, True), fill=WHITE)


def draw_tool_rake(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    top = y0 + 110
    draw.line((cx - 130, top, cx + 90, top + 300), fill="#A9743B", width=20)
    hx, hy = cx + 90, top + 300
    draw.line((hx - 120, hy - 30, hx + 120, hy + 30), fill="#46525E", width=16)
    for k in range(7):
        tx = hx - 120 + k * 40
        ty = hy - 30 + k * 10
        draw.line((tx, ty, tx - 12, ty + 78), fill="#46525E", width=10)
    draw.rectangle((x0 + 30, y1 - 130, x1 - 30, y1 - 30), fill=SOIL)
    draw.text((x0 + 36, y1 - 76), "rake - leveling", font=font(24, True), fill=WHITE)


def draw_paw(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    cy = y0 + int((y1 - y0) * 0.55)
    draw.ellipse((cx - 90, cy - 30, cx + 90, cy + 150), fill="#C98038")
    for dx, dy in ((-120, -90), (-40, -130), (40, -130), (120, -90)):
        draw.ellipse((cx + dx - 34, cy + dy - 34, cx + dx + 34, cy + dy + 34), fill="#C98038")
    draw.ellipse((cx - 16, cy - 220, cx + 16, cy - 160), fill="#BFE3F7")
    draw.ellipse((cx + 120, cy - 200, cx + 152, cy - 140), outline="#BFE3F7", width=6)
    draw.text((x0 + 36, y1 - 60), "clean and healthy", font=font(24, True), fill=WHITE)


def draw_vegetable(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    base = y1 - 90
    for dx, angle in ((-70, -30), (0, 0), (70, 30)):
        leaf_w = 74
        lx = cx + dx
        draw.ellipse((lx - leaf_w, base - 260, lx + leaf_w, base - 20), fill=LEAF)
        draw.line((lx, base - 240, lx, base - 30), fill="#1E7A46", width=8)
    draw.rectangle((cx - 150, base - 40, cx + 150, base + 40), fill="#7A4A21")
    for k in range(5):
        bx = cx - 120 + k * 60
        draw.ellipse((bx, base - 20, bx + 30, base + 14), fill="#9C5E2E")
    for bx, by, br in ((x0 + 120, y0 + 130, 26), (x1 - 150, y0 + 170, 20)):
        draw.ellipse((bx - br, by - br, bx + br, by + br), outline="#BFE3F7", width=6)
    draw.text((x0 + 36, y1 - 60), "rinse fast, keep vitamins", font=font(24, True), fill=WHITE)


def draw_weeds(draw, box):
    x0, y0, x1, y1 = box
    cx = x0 + (x1 - x0) // 2
    ground = y1 - 110
    draw.rectangle((x0 + 30, ground, x1 - 30, y1 - 30), fill=SOIL)
    for k in range(3):
        wx = cx - 160 + k * 160
        draw.line((wx, ground, wx, ground - 120), fill=LEAF, width=8)
        draw.ellipse((wx - 34, ground - 130, wx - 4, ground - 84), fill=LEAF)
        draw.ellipse((wx + 4, ground - 140, wx + 34, ground - 94), fill=LEAF)
        draw.line((wx - 46, ground - 170, wx + 46, ground - 60), fill=RED, width=10)
        draw.line((wx - 46, ground - 60, wx + 46, ground - 170), fill=RED, width=10)
    hx, hy = cx + 40, ground - 260
    draw.rounded_rectangle((hx - 30, hy, hx + 120, hy + 56), radius=20, fill="#C98038")
    draw.text((x0 + 36, y1 - 60), "weed by hand, no chemicals", font=font(24, True), fill=WHITE)


TOPIC_DRAWERS = {
    "trees": draw_tree,
    "honey": draw_honey_jar,
    "laundry": draw_laundry,
    "cooking": draw_cooking,
    "terrace": draw_terrace,
    "water": draw_water,
    "tools": draw_tool_rake,
    "pets": draw_paw,
    "vegetables": draw_vegetable,
    "weeds": draw_weeds,
}


def draw_topic_illustration(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], topic: str, emphasis: str = "concept") -> None:
    if topic == "soil_pollution":
        draw_soil_illustration(draw, box, emphasis)
        return
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=30, fill=SKY)
    drawer = TOPIC_DRAWERS.get(topic)
    if drawer:
        drawer(draw, box)
    else:
        draw_centered(draw, box, "CONCEPT", font(76, True), GREEN)


def draw_step_slide(img: Image.Image, draw: ImageDraw.ImageDraw, section: dict, crop_path: Path | None) -> None:
    header(draw, section["title"], "SOLVE IT STEP BY STEP")
    idx = section.get("step_index", 1)
    total = section.get("total_steps", 1)
    steps = section.get("all_steps", [])
    draw.rounded_rectangle((90, 205, 1100, 720), radius=38, fill=CARD)
    draw.ellipse((135, 250, 285, 400), fill=GREEN)
    draw_centered(draw, (135, 250, 285, 400), str(idx), font(76, True), NAVY)
    draw_text_fit(draw, (340, 260), section.get("display_text", section["text"]), 690, 350, 48, WHITE, True, 16)
    progress_w = 700
    x0 = 340
    y0 = 640
    draw.rounded_rectangle((x0, y0, x0 + progress_w, y0 + 18), radius=9, fill=NAVY_2)
    draw.rounded_rectangle((x0, y0, x0 + int(progress_w * idx / max(total, 1)), y0 + 18), radius=9, fill=GREEN)

    if idx == 1 and crop_path:
        paste_question_image(img, crop_path, (1140, 255, 1830, 760))
        draw_centered(draw, (1140, 785, 1830, 850), "Keep the question in mind", font(28, True), AMBER)
    elif idx == 2:
        options = section.get("options", {})
        correct = section.get("correct_answer")
        y = 265
        for letter, text in options.items():
            if letter == correct:
                continue
            draw.rounded_rectangle((1170, y, 1810, y + 145), radius=24, fill=CARD)
            draw.ellipse((1205, y + 34, 1285, y + 114), fill=RED)
            draw_centered(draw, (1205, y + 34, 1285, y + 114), letter, font(38, True), NAVY)
            draw_text_fit(draw, (1325, y + 33), text, 430, 82, 30, WHITE, True, 6)
            y += 175
        draw_centered(draw, (1140, 800, 1830, 865), "Useful — but not the intended cause", font(25, True), AMBER)
    elif idx == 3:
        draw_topic_illustration(draw, (1140, 245, 1830, 870), section.get("visual", "concept"), "runoff")
    else:
        draw.rounded_rectangle((1140, 245, 1830, 870), radius=30, fill=SKY)
        draw_centered(draw, (1140, 245, 1830, 870), "PROVE IT", font(66, True), GREEN)

    if idx > 1:
        display_steps = section.get("all_step_displays") or steps
        previous = "\n".join(f"✓ {step}" for step in display_steps[:idx - 1])
        draw_text_fit(draw, (150, 735), previous, 900, 110, 25, MUTED, False, 6)
    else:
        draw.text((150, 755), "Follow the reasoning one step at a time.", font=font(28), fill=MUTED)


def make_slide(section: dict, crop_path: Path | None, out_path: Path) -> Path:
    img, draw = base_slide()
    kind = section["kind"]
    if kind == "hook":
        draw.text((70, 112), "CAN YOU", font=font(84, True), fill=WHITE)
        draw.text((70, 205), "SOLVE IT?", font=font(84, True), fill=GREEN)
        draw.rounded_rectangle((70, 355, 1040, 705), radius=34, fill=CARD)
        draw_text_fit(draw, (115, 405), section["text"], 880, 240, 43, WHITE, False, 14)
        draw.rounded_rectangle((70, 770, 690, 845), radius=26, fill=AMBER)
        draw_centered(draw, (70, 770, 690, 845), "TRY BEFORE THE ANSWER", font(30, True), NAVY)
        if crop_path:
            placed = paste_question_image(img, crop_path, (1080, 250, 1830, 820))
            if placed:
                px, py, pw, ph = placed
                cover_y = py + int(ph * 0.47)
                draw.rounded_rectangle((px - 16, cover_y, px + pw + 16, py + ph + 16), radius=24, fill=NAVY, outline=AMBER, width=4)
                draw_centered(draw, (px - 16, cover_y, px + pw + 16, py + ph + 16), "OPTIONS REVEALED NEXT", font(25, True), AMBER)
    elif kind == "question":
        header(draw, section.get("title", "Read the complete question"))
        if crop_path:
            paste_question_image(img, crop_path, (130, 205, 1790, 875))
    elif kind == "options":
        header(draw, section.get("title", "Examine the options"))
        if crop_path:
            paste_question_image(img, crop_path, (70, 220, 900, 850))
        x = 960
        y = 230
        for letter, text in section.get("options", {}).items():
            draw.rounded_rectangle((x, y, 1835, y + 135), radius=24, fill=CARD)
            draw.ellipse((x + 28, y + 30, x + 105, y + 107), fill=GREEN)
            draw_centered(draw, (x + 28, y + 30, x + 105, y + 107), letter, font(37, True), NAVY)
            draw_text_fit(draw, (x + 140, y + 30), text, 680, 82, 34, WHITE, True, 6)
            y += 160
        draw.text((960, 165), "Read all four options carefully.", font=font(27, True), fill=AMBER)
    elif kind == "attempt":
        header(draw, "Your turn", "PAUSE • THINK • CHOOSE")
        if crop_path:
            paste_question_image(img, crop_path, (80, 195, 1465, 855))
        draw.rounded_rectangle((1490, 235, 1840, 885), radius=34, fill=CARD)
        draw_centered(draw, (1490, 270, 1840, 340), "YOUR TURN", font(34, True), AMBER)
        draw.ellipse((1545, 410, 1785, 650), fill=NAVY_2, outline=GREEN, width=7)
        draw_centered(draw, (1545, 410, 1785, 650), "10", font(100, True), WHITE)
        draw_centered(draw, (1515, 690, 1815, 780), "Choose A, B, C or D", font(29, True), WHITE)
        draw_centered(draw, (1515, 795, 1815, 855), "Pause if you need more time", font(23), MUTED)
    elif kind == "explain":
        header(draw, section["title"], "UNDERSTAND THE IDEA")
        draw.rounded_rectangle((90, 210, 1120, 900), radius=34, fill=CARD)
        draw.rectangle((90, 210, 108, 900), fill=GREEN)
        idx = section.get("explanation_index", 1)
        total = section.get("explanation_total", 1)
        draw.text((150, 252), f"KEY IDEA {idx} OF {total}", font=font(28, True), fill=AMBER)
        draw_text_fit(draw, (150, 330), section.get("display", section["text"]), 890, 370, 52, WHITE, True, 16)
        dots_x = 150
        for n in range(total):
            color = GREEN if n + 1 == idx else NAVY_2
            draw.ellipse((dots_x + n * 55, 800, dots_x + n * 55 + 28, 828), fill=color)
        draw_topic_illustration(draw, (1160, 245, 1830, 870), section.get("visual", "concept"), section.get("emphasis", "concept"))
    elif kind == "step":
        draw_step_slide(img, draw, section, crop_path)
    elif kind == "eliminate":
        header(draw, section["title"])
        if section.get("elimination_letter"):
            letter = section["elimination_letter"]
            idx = section.get("elimination_index", 1)
            total = section.get("elimination_total", 3)
            draw.text((130, 162), "Check each option one at a time.", font=font(26, True), fill=AMBER)
            draw.rounded_rectangle((190, 250, 1730, 700), radius=42, fill=CARD)
            draw.ellipse((270, 355, 430, 515), fill=RED)
            draw_centered(draw, (270, 355, 430, 515), letter, font(82, True), NAVY)
            draw_text_fit(draw, (520, 330), section.get("display_text", section["text"]), 1080, 220, 54, WHITE, True, 14)
            draw.text((520, 585), "Useful in the right conditions — but not the intended cause.", font=font(30, True), fill=AMBER)
            cx0 = 760
            letters = section.get("elimination_letters") or list("ABCD"[:total])
            for n in range(total):
                cx = cx0 + n * 140
                active = n + 1 == idx
                done = n + 1 < idx
                color = GREEN if active else (AMBER if done else NAVY_2)
                draw.ellipse((cx, 790, cx + 58, 848), fill=color)
                draw_centered(draw, (cx, 790, cx + 58, 848), letters[n] if n < len(letters) else str(n + 1), font(25, True), NAVY)
        elif section.get("elimination_key") and section.get("options"):
            # Question screenshot on the left, the real options on the right with
            # eliminated letters struck out - the viewer can see exactly which
            # choices fall away and infer what remains.
            if crop_path:
                paste_question_image(img, crop_path, (60, 175, 1010, 900))
            options = section["options"]
            correct = section.get("correct_answer", "")
            eliminated = [l for l in options if l != correct]
            # Compressed vertical rhythm: cards + banner must end above the
            # caption zone (~y 970+) so burned-in subtitles never overlap.
            y = 180
            for letter, text in options.items():
                wrong = letter in eliminated
                card_fill = CARD if wrong else NAVY_2
                draw.rounded_rectangle((1060, y, 1860, y + 122), radius=22, fill=card_fill,
                                       outline=RED if wrong else GREEN, width=4 if wrong else 6)
                badge = RED if wrong else GREEN
                draw.ellipse((1095, y + 26, 1167, y + 98), fill=badge)
                draw_centered(draw, (1095, y + 26, 1167, y + 98), letter, font(34, True), NAVY)
                draw_text_fit(draw, (1205, y + 24), text, 600, 76, 28, WHITE if wrong else GREEN, True, 5)
                if wrong:
                    draw.line((1075, y + 61, 1845, y + 61), fill=RED, width=6)
                    draw.line((1095 + 66, y + 42, 1095 + 6, y + 82), fill=NAVY, width=7)
                    draw.line((1095 + 6, y + 42, 1095 + 66, y + 82), fill=NAVY, width=7)
                y += 141
            draw.rounded_rectangle((1060, y + 4, 1860, y + 118), radius=24, fill=NAVY_2, outline=AMBER, width=5)
            draw_text_fit(draw, (1095, y + 26), section.get("display_text", section["text"]), 710, 72, 27, AMBER, True, 6)
        else:
            lines = [line.strip() for line in section.get("display_text", section["text"]).splitlines() if line.strip()]
            option_lines = [line for line in lines if line[:1] in "ABCD" and len(line) > 2 and line[1] == "."]
            note_lines = [line for line in lines if line not in option_lines]
            if len(option_lines) >= 3:
                y = 225
                for line in option_lines[:3]:
                    letter = line.split(".", 1)[0]
                    draw.rounded_rectangle((130, y, 1790, y + 142), radius=26, fill=CARD)
                    draw.ellipse((170, y + 32, 255, y + 117), fill=RED)
                    draw_centered(draw, (170, y + 32, 255, y + 117), letter, font(39, True), NAVY)
                    body = line.split(".", 1)[1].strip()
                    draw_text_fit(draw, (305, y + 30), body, 1390, 86, 34, WHITE, True, 7)
                    y += 170
                note = note_lines[0] if note_lines else "Proper management matters when comparing the options."
                draw.rounded_rectangle((130, 770, 1790, 875), radius=24, fill=NAVY_2)
                draw_text_fit(draw, (175, 795), note, 1600, 58, 29, AMBER, True, 5)
            else:
                draw.rounded_rectangle((130, 260, 1790, 760), radius=38, fill=CARD)
                draw.rectangle((130, 260, 150, 760), fill=RED)
                draw_text_fit(draw, (200, 325), section["text"], 1490, 330, 50, WHITE, True, 16)
    elif kind == "answer":
        header(draw, section["title"])
        if crop_path:
            # No highlight overlay on the screenshot: its position is estimated
            # from fixed height fractions, which lands on the wrong row for
            # crops whose layout differs. The answer text below states the full
            # correct option, so the screenshot stays clean.
            paste_question_image(img, crop_path, (210, 175, 1710, 650))
        draw.rounded_rectangle((150, 705, 1770, 920), radius=38, fill=GREEN)
        draw_text_fit(draw, (210, 755), section["text"], 1560, 120, 57, NAVY, True, 12)
    elif kind == "tip":
        header(draw, section["title"])
        draw.rounded_rectangle((130, 235, 1790, 820), radius=42, fill=CARD)
        draw.rectangle((130, 235, 150, 820), fill=AMBER)
        draw.text((200, 285), "EXAM SMART", font=font(32, True), fill=AMBER)
        keywords = section.get("keywords", [])
        text_height = 260 if keywords else 350
        draw_text_fit(draw, (200, 350), section["text"], 1480, text_height, 48, WHITE, True, 16)
        if keywords:
            x = 200
            widths = [300, 300, 430]
            for idx, keyword in enumerate(keywords[:3]):
                width = widths[idx] if idx < len(widths) else 330
                draw.rounded_rectangle((x, 650, x + width, 745), radius=28, fill=NAVY_2, outline=AMBER, width=4)
                draw_centered(draw, (x, 650, x + width, 745), keyword.upper(), font(27, True), AMBER)
                x += width + 40
    else:
        header(draw, "Quick recap")
        bullets = section.get("bullets") or [section["text"]]
        y = 230
        for idx, bullet in enumerate(bullets[:3], start=1):
            draw.rounded_rectangle((150, y, 1770, y + 165), radius=30, fill=CARD)
            draw.ellipse((195, y + 42, 280, y + 127), fill=GREEN)
            draw_centered(draw, (195, y + 42, 280, y + 127), str(idx), font(39, True), NAVY)
            draw_text_fit(draw, (330, y + 38), bullet, 1340, 96, 38, WHITE, True, 8)
            y += 195
        draw.rounded_rectangle((150, 820, 900, 900), radius=28, fill=GREEN)
        draw_centered(draw, (150, 820, 900, 900), "NEXT QUESTION →", font(34, True), NAVY)
        teaser = section.get("next_teaser") or "Same calm method. Same exam-smart thinking."
        draw.text((950, 842), teaser, font=font(28, True), fill=AMBER)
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
    draw.text((48, 98), "PAST PAPER", font=font(76, True), fill=WHITE)
    draw.text((48, 184), "REVISION", font=font(76, True), fill=AMBER)
    draw.text((48, 286), "Question • Answer • Why", font=font(35), fill=MUTED)
    draw.rounded_rectangle((48, 590, 465, 664), radius=24, fill=GREEN)
    draw_centered(draw, (48, 590, 465, 664), "CAN YOU SOLVE IT?", font(28, True), NAVY)
    draw_soil_illustration(draw, (790, 120, 1225, 610))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    return out_path
