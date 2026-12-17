"""Grade 8 Pre-Technical Studies thumbnail — researched winner DNA:
high-contrast stroked type, exam-specific badges, and an explicit practice-paper card."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1280, 720
ANTON = "assets/fonts/Anton-Regular.ttf"
OSWALD = "assets/fonts/Oswald-Bold.ttf"
NAVY = (8, 24, 48)
BLUE = (16, 65, 120)
GREEN = (22, 163, 74)
AMBER = (245, 158, 11)
YELLOW = (255, 215, 0)
WHITE = (255, 255, 255)
RED = (220, 38, 38)
BLACK = (0, 0, 0)


def stroke_text(draw, pos, text, fnt, fill, stroke, sw):
    x, y = pos
    for dx in range(-sw, sw + 1):
        for dy in range(-sw, sw + 1):
            if dx * dx + dy * dy <= sw * sw:
                draw.text((x + dx, y + dy), text, font=fnt, fill=stroke)
    draw.text((x, y), text, font=fnt, fill=fill)


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def build(out_path="data/final/grade8-pretech-thumbnail.png"):
    # Deep technical-blue gradient.
    img = Image.new("RGB", (W, H), NAVY)
    px = img.load()
    for y in range(H):
        for x in range(W):
            t = (x / W * 0.55 + y / H * 0.45)
            px[x, y] = (int(7 + 10 * t), int(22 + 38 * t), int(45 + 70 * t))

    # Blueprint grid and diagonal construction lines.
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, W, 64):
        gd.line((x, 0, x, H), fill=(75, 145, 205, 28), width=1)
    for y in range(0, H, 64):
        gd.line((0, y, W, y), fill=(75, 145, 205, 28), width=1)
    gd.line((0, 650, 760, 0), fill=(255, 215, 0, 28), width=5)
    gd.line((170, 720, 980, 0), fill=(255, 255, 255, 18), width=3)
    img = Image.alpha_composite(img.convert("RGBA"), grid).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Left type stack: maximum small-size legibility.
    f_grade = ImageFont.truetype(ANTON, 100)
    f_pretech = ImageFont.truetype(ANTON, 112)
    f_full = ImageFont.truetype(ANTON, 96)
    f_num = ImageFont.truetype(ANTON, 92)
    x, y = 42, 76
    stroke_text(draw, (x, y), "GRADE 8", f_grade, WHITE, BLACK, 6)
    stroke_text(draw, (x, y + 110), "PRE-TECH", f_pretech, YELLOW, BLACK, 7)
    stroke_text(draw, (x, y + 238), "FULL PAPER", f_full, WHITE, BLACK, 6)
    stroke_text(draw, (x, y + 348), "33 QUESTIONS", f_num, (80, 225, 125), BLACK, 6)

    # Badge row.
    bf = ImageFont.truetype(OSWALD, 34)
    badges = [("WITH ANSWERS", GREEN, WHITE), ("END TERM 2", AMBER, NAVY)]
    bx, by = x, y + 486
    for text, color, fg in badges:
        tw = draw.textlength(text, font=bf)
        rounded(draw, (bx, by, bx + tw + 34, by + 54), 9, color)
        draw.text((bx + 17, by + 9), text, font=bf, fill=fg)
        bx += tw + 34 + 16

    # Mock practice-paper card on the right. This is deliberately marked as practice,
    # not represented as a real KNEC paper.
    card = Image.new("RGBA", (520, 620), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((8, 8, 512, 612), radius=18, fill=(248, 248, 242, 255), outline=(255, 210, 55, 255), width=6)
    cd.rectangle((8, 8, 512, 72), fill=(13, 45, 84, 255))
    hf = ImageFont.truetype(ANTON, 32)
    sf = ImageFont.truetype(OSWALD, 22)
    sf2 = ImageFont.truetype(OSWALD, 18)
    cd.text((32, 23), "PRACTICE PAPER", font=hf, fill=WHITE)
    cd.text((32, 92), "PRE-TECHNICAL STUDIES", font=hf, fill=(10, 35, 66))
    cd.text((32, 138), "GRADE 8  •  END TERM 2", font=sf, fill=(80, 80, 80))
    cd.line((32, 174, 488, 174), fill=(20, 55, 95), width=3)
    # Question lines.
    for yy, ww in [(204, 420), (232, 380), (260, 435), (288, 340)]:
        cd.line((32, yy, 32 + ww, yy), fill=(120, 120, 120), width=3)
    cd.rounded_rectangle((32, 318, 105, 354), radius=7, fill=(245, 158, 11, 255))
    cd.text((48, 326), "TOOLS", font=sf2, fill=(8, 24, 48))
    # Recreated hammer diagram from the production itself.
    hammer = Image.open("data/g8pretech/media/q23-measuring-tools.jpg").convert("RGB")
    hammer.thumbnail((440, 220), Image.LANCZOS)
    card.paste(hammer, (40, 370))
    cd.rectangle((40, 370, 40 + hammer.width, 370 + hammer.height), outline=(190, 190, 190), width=2)
    # Slight rotation and shadow.
    shadow = Image.new("RGBA", (560, 660), (0, 0, 0, 0))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 135))
    shadow.paste(sh, (22, 24))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    rot_card = card.rotate(-3, expand=True, resample=Image.BICUBIC)
    img = img.convert("RGBA")
    img.alpha_composite(shadow.rotate(-3, expand=True, resample=Image.BICUBIC), (696, 34))
    img.alpha_composite(rot_card, (700, 28))
    img = img.convert("RGB")
    draw = ImageDraw.Draw(img)

    img.save(out_path, quality=94)
    img.resize((320, 180), Image.LANCZOS).save("data/final/grade8-pretech-thumbnail-small.png")
    print("saved", out_path)


if __name__ == "__main__":
    build()
