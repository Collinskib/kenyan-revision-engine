"""Grade 9 Agriculture thumbnail — winner DNA: huge stroked type, dark bg, farm imagery."""
import hashlib
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
ANTON = "assets/fonts/Anton-Regular.ttf"
OSWALD = "assets/fonts/Oswald-Bold.ttf"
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
            if dx * dx + dy * dy <= sw * sw:
                draw.text((x + dx, y + dy), text, font=fnt, fill=stroke)
    draw.text((x, y), text, font=fnt, fill=fill)

def build(out_path):
    img = Image.new("RGB", (W, H), NAVY)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(H):
        r = int(20 + 30 * i / H)
        gd.line([(0, i), (W, i)], fill=(6, r + 30, 30))
    img = Image.blend(img, glow, 0.55)
    streak = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(streak)
    sd.polygon([(0, H), (420, 0), (520, 0), (100, H)], fill=(22, 163, 74, 40))
    sd.polygon([(0, H), (520, 0), (560, 0), (140, H)], fill=(245, 158, 11, 28))
    img = Image.alpha_composite(img.convert("RGBA"), streak).convert("RGB")
    draw = ImageDraw.Draw(img)

    # right panel: kenya farm landscape
    key = hashlib.sha1("kenya farm landscape".encode()).hexdigest()[:12]
    art = Image.open(f"data/g9agri/pixabay_cache/{key}.jpg").convert("RGB")
    scale = 590 / art.width
    art = art.resize((590, int(art.height * scale)), Image.LANCZOS)
    if art.height < 500:
        scale = 500 / art.height
        art = art.resize((int(art.width * scale), 500), Image.LANCZOS)
    x0 = max(0, (art.width - 560) // 2)
    art = art.crop((x0, 0, x0 + 560, min(art.height, 500)))
    draw.rounded_rectangle((652, 100, 1244, 620), radius=18, fill=(255, 255, 255))
    img.paste(art, (668, 110 + (500 - art.height) // 2))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((652, 100, 1244, 620), radius=18, outline=AMBER, width=5)
    draw.rectangle((952, 88, 1244, 134), fill=RED)
    rf = ImageFont.truetype(ANTON, 30)
    draw.text((982, 95), "PRACTICE PAPER", font=rf, fill=WHITE)

    x = 44
    y = 88
    f_big = ImageFont.truetype(ANTON, 96)
    f_mid = ImageFont.truetype(ANTON, 82)
    stroke_text(draw, (x, y), "GRADE 9", f_big, WHITE, (0, 0, 0), 5)
    stroke_text(draw, (x, y + 108), "AGRICULTURE", f_mid, YELLOW, (0, 0, 0), 5)
    stroke_text(draw, (x, y + 210), "END TERM 2", f_mid, (80, 220, 120), (0, 0, 0), 5)
    stroke_text(draw, (x, y + 312), "FULL REVISION", f_mid, WHITE, (0, 0, 0), 5)

    bf = ImageFont.truetype(OSWALD, 34)
    badges = [("42 QUESTIONS", GREEN), ("WITH ANSWERS", AMBER), ("KJSEA", RED)]
    bx = x
    by = y + 440
    for text, color in badges:
        tw = draw.textlength(text, font=bf)
        draw.rounded_rectangle((bx, by, bx + tw + 36, by + 54), radius=10, fill=color)
        draw.text((bx + 18, by + 10), text, font=bf, fill=NAVY if color != RED else WHITE)
        bx += tw + 36 + 18

    img.save(out_path, quality=92)
    print("saved", out_path)

build("data/final/grade9-agriculture-thumbnail.png")
img = Image.open("data/final/grade9-agriculture-thumbnail.png")
img.resize((320, 180)).save("/tmp/g9-thumb-small.png")
