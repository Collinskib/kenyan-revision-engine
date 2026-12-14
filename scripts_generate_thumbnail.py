"""Thumbnail generator — patterns derived from winning Kenyan revision thumbnails."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1280, 720
ANTON = "assets/fonts/Anton-Regular.ttf"
NAVY = (11, 30, 51)
GREEN = (22, 163, 74)
AMBER = (245, 158, 11)
YELLOW = (255, 215, 0)
WHITE = (255, 255, 255)
RED = (220, 38, 38)

def stroke_text(draw, pos, text, fnt, fill, stroke, sw):
    x, y = pos
    for dx in range(-sw, sw + 1):
        for dy in range(-sw, sw + 1):
            if dx*dx + dy*dy <= sw*sw:
                draw.text((x + dx, y + dy), text, font=fnt, fill=stroke)
    draw.text((x, y), text, font=fnt, fill=fill)

def build(out_path, variant="a"):
    img = Image.new("RGB", (W, H), NAVY)
    # vertical green glow gradient on right side
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(H):
        r = int(20 + 30 * i / H)
        gd.line([(0, i), (W, i)], fill=(6, r + 30, 30))
    img = Image.blend(img, glow, 0.55)
    draw = ImageDraw.Draw(img)

    # diagonal accent streaks (like winner 1's light streaks)
    streak = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(streak)
    sd.polygon([(0, H), (420, 0), (520, 0), (100, H)], fill=(22, 163, 74, 40))
    sd.polygon([(0, H), (520, 0), (560, 0), (140, H)], fill=(245, 158, 11, 28))
    img.paste(Image.alpha_composite(img.convert("RGBA"), streak).convert("RGB"), (0, 0))
    draw = ImageDraw.Draw(img)

    # right panel: real paper screenshot fragment, tilted feel via crop
    crop = Image.open("data/science/qcrops/q15.png").convert("RGB")
    scale = 560 / crop.width
    crop = crop.resize((560, int(crop.height * scale)), Image.LANCZOS)
    ch = min(crop.height, 470)
    crop = crop.crop((0, 0, 560, ch))
    # card behind it
    draw.rounded_rectangle((660, 108, 1252, 612), radius=18, fill=(255, 255, 255))
    img.paste(crop, (676, 128 + (470 - ch) // 2))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((660, 108, 1252, 612), radius=18, outline=AMBER, width=5)
    # "REAL PAPER" ribbon on the card corner
    draw.rectangle((1000, 96, 1252, 142), fill=RED)
    rf = ImageFont.truetype(ANTON, 30)
    draw.text((1030, 103), "REAL PAPER INSIDE", font=rf, fill=WHITE)

    # main text stack, left side
    x = 48
    y = 96
    f_grade = ImageFont.truetype(ANTON, 108)
    f_sci = ImageFont.truetype(ANTON, 100)
    f_rev = ImageFont.truetype(ANTON, 92)
    stroke_text(draw, (x, y), "GRADE 8", f_grade, WHITE, (0, 0, 0), 5)
    y += 122
    stroke_text(draw, (x, y), "INTEGRATED", f_sci, YELLOW, (0, 0, 0), 5)
    y += 112
    stroke_text(draw, (x, y), "SCIENCE", f_sci, YELLOW, (0, 0, 0), 5)
    y += 124
    stroke_text(draw, (x, y), "FULL REVISION", f_rev, (74, 222, 128), (0, 0, 0), 5)

    # bottom badges
    bf = ImageFont.truetype(ANTON, 34)
    bx = x
    by = 590
    for label, color, tw in (("TERM 1 MIDTERM", RED, 268), ("WITH ANSWERS", GREEN, 250), ("CBC KJSEA", AMBER, 208)):
        draw.rounded_rectangle((bx, by, bx + tw, by + 58), radius=10, fill=color)
        draw.text((bx + 18, by + 12), label, font=bf, fill=WHITE if color != AMBER else NAVY)
        bx += tw + 16

    img.save(out_path, quality=93)
    return out_path

if __name__ == "__main__":
    out = build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/thumb-v1.png")
    print("saved", out)
