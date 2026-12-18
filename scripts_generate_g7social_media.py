"""Generate original educational diagrams for the Grade 7 Social Studies production."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path("data/g7social/media")
OUT.mkdir(parents=True, exist_ok=True)
SRC = Path("data/papers/g7media")
ANTON = "assets/fonts/Anton-Regular.ttf"
OSWALD = "assets/fonts/Oswald-Bold.ttf"
NAVY = (9, 24, 48)
PANEL = (16, 49, 91)
GREEN = (22, 163, 74)
BLUE = (55, 174, 240)
AMBER = (245, 158, 11)
WHITE = (255, 255, 255)
RED = (200, 30, 30)
BLACK = (20, 20, 20)


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, fnt, width):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        test = (cur + " " + word).strip()
        if draw.textlength(test, font=fnt) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def base(title):
    im = Image.new("RGB", (1200, 800), NAVY)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1200, 12), fill=GREEN)
    d.rounded_rectangle((34, 32, 1166, 126), radius=20, fill=PANEL)
    f = font(ANTON, 52)
    while d.textlength(title, font=f) > 1040 and f.size > 34:
        f = font(ANTON, f.size - 3)
    d.text((64, 54), title, font=f, fill=WHITE)
    return im, d


def pill_node(d, xy, text, fill=BLUE, text_fill=WHITE, max_width=320):
    x, y = xy
    f = font(OSWALD, 30)
    lines = wrap(d, text.upper(), f, max_width - 42)
    h = 34 * len(lines) + 30
    w = max(max((d.textlength(line, font=f) for line in lines), default=80) + 42, 180)
    d.rounded_rectangle((x - w/2, y - h/2, x + w/2, y + h/2), radius=22, fill=fill)
    yy = y - h/2 + 14
    for line in lines:
        d.text((x - d.textlength(line, font=f)/2, yy), line, font=f, fill=text_fill)
        yy += 34
    return (x - w/2, y - h/2, x + w/2, y + h/2)


def note_bar(d, note, y=710):
    nf = font(OSWALD, 30)
    lines = wrap(d, note, nf, 1040)
    yy = y - 34 * len(lines)
    for line in lines:
        d.text((600 - d.textlength(line, font=nf)/2, yy), line, font=nf, fill=AMBER)
        yy += 34


def central_network(filename, title, center, nodes, note):
    im, d = base(title)
    cx, cy = 600, 430
    coords = [(200, 250), (1000, 250), (200, 610), (1000, 610), (600, 230), (600, 645)]
    # connector lines first so the centre circle and label sit cleanly on top
    pill_boxes = []
    for i, node in enumerate(nodes[:6]):
        x, y = coords[i]
        w_est = 220
        edge_x = x - w_est/2 if x < cx else x + w_est/2
        d.line((edge_x, y, cx, cy), fill=BLUE, width=7)
    for i, node in enumerate(nodes[:6]):
        x, y = coords[i]
        pill_boxes.append(pill_node(d, (x, y), node))
    d.ellipse((430, 260, 770, 600), fill=GREEN)
    f = font(ANTON, 48)
    lines = wrap(d, center.upper(), f, 300)
    yy = 430 - 29 * len(lines)
    for line in lines:
        d.text((cx - d.textlength(line, font=f)/2, yy), line, font=f, fill=WHITE)
        yy += 58
    note_bar(d, note)
    im.save(OUT / filename)


# ---------------------------------------------------------------- Kwea area map
def kwea_map():
    im = Image.new("RGB", (1200, 900), (240, 238, 220))
    d = ImageDraw.Draw(im)
    f_title = font(ANTON, 44)
    f_key = font(OSWALD, 24)
    f_lab = font(OSWALD, 26)
    f_small = font(OSWALD, 22)
    d.rectangle((0, 0, 1200, 64), fill=(13, 45, 84))
    d.text((30, 12), "MAP OF KWEA AREA", font=f_title, fill=WHITE)
    # lake in NW
    d.ellipse((60, 100, 290, 260), fill=(140, 200, 240), outline=(60, 120, 180), width=4)
    d.text((105, 165), "Lake Kwea", font=f_lab, fill=(20, 60, 110))
    # river from SE highlands flowing NW into lake
    pts = [(1020, 830), (900, 720), (760, 620), (620, 540), (480, 450), (360, 340), (250, 240)]
    d.line(pts, fill=(60, 120, 200), width=12, joint="curve")
    d.text((700, 600), "R. Kwea", font=f_small, fill=(30, 80, 160))
    # forest patch west
    for tx, ty in [(330, 130), (380, 160), (350, 200), (410, 130)]:
        d.polygon([(tx, ty), (tx-18, ty+34), (tx+18, ty+34)], fill=(30, 110, 50))
    d.text((330, 230), "Forest", font=f_small, fill=(20, 80, 40))
    # murram road across the map (length crafted to match ~6 km on the scale)
    road = [(150, 700), (330, 640), (520, 590), (700, 545), (830, 510)]
    for i in range(len(road)-1):
        d.line((road[i], road[i+1]), fill=(150, 110, 70), width=10)
    d.text((300, 660), "Murram road", font=f_small, fill=(120, 80, 40))
    # Kwea town centre
    d.rectangle((560, 300, 700, 400), outline=(90, 90, 90), width=4, fill=(230, 210, 190))
    d.text((566, 340), "Kwea Town", font=f_small, fill=(60, 40, 20))
    # school
    d.rectangle((580, 430, 640, 470), fill=(240, 240, 240), outline=(40, 40, 40), width=3)
    d.text((568, 478), "School", font=f_small, fill=(40, 40, 40))
    # church
    d.rectangle((680, 430, 730, 470), fill=(240, 240, 240), outline=(40, 40, 40), width=3)
    d.line((705, 412, 705, 432), fill=(40, 40, 40), width=4)
    d.line((695, 420, 715, 420), fill=(40, 40, 40), width=4)
    d.text((672, 478), "Church", font=f_small, fill=(40, 40, 40))
    # hospital
    d.rectangle((770, 430, 830, 470), fill=(240, 240, 240), outline=(40, 40, 40), width=3)
    d.line((800, 438, 800, 462), fill=RED, width=5)
    d.line((788, 450, 812, 450), fill=RED, width=5)
    d.text((764, 478), "Hospital", font=f_small, fill=(40, 40, 40))
    # police post
    d.rectangle((870, 430, 930, 470), fill=(240, 240, 240), outline=(40, 40, 40), width=3)
    d.text((862, 478), "Police", font=f_small, fill=(40, 40, 40))
    # maize farm east
    for mx in range(880, 1060, 40):
        for my in range(140, 300, 40):
            d.line((mx, my, mx, my+16), fill=(60, 130, 40), width=4)
    d.text((880, 310), "Maize farm", font=f_small, fill=(50, 100, 30))
    # cattle ranch south
    d.rectangle((300, 740, 560, 860), outline=(120, 80, 40), width=4)
    d.text((340, 790), "Cattle ranch", font=f_lab, fill=(100, 60, 20))
    # market near town
    d.ellipse((740, 330, 800, 390), outline=(160, 60, 60), width=5)
    d.text((724, 396), "Market", font=f_small, fill=(140, 50, 50))
    # fishing activity on lake
    d.line((150, 150, 190, 150), fill=(60, 60, 60), width=3)
    d.line((170, 132, 170, 150), fill=(60, 60, 60), width=3)
    d.line((170, 132, 200, 150), fill=(60, 60, 60), width=3)
    d.text((120, 270), "Fishing", font=f_small, fill=(20, 60, 110))
    # north arrow
    d.polygon([(1100, 100), (1086, 150), (1114, 150)], fill=(20, 20, 20))
    d.line((1100, 150, 1100, 190), fill=(20, 20, 20), width=5)
    d.text((1090, 195), "N", font=font(ANTON, 34), fill=(20, 20, 20))
    # scale bar: 5 segments of 110px per kilometre; the murram road spans ~6 of them
    sx, sy = 90, 845
    seg = 110
    for i in range(5):
        fill = (20, 20, 20) if i % 2 == 0 else (240, 238, 220)
        d.rectangle((sx + i*seg, sy, sx + (i+1)*seg, sy+14), fill=fill, outline=(20, 20, 20))
    for i in range(6):
        d.text((sx + i*seg - 8, sy+18), str(i), font=f_small, fill=(20, 20, 20))
    d.text((sx + 6*seg + 14, sy+18), "Km", font=f_small, fill=(20, 20, 20))
    im.save(OUT / "kwea-area-map.png")


# ---------------------------------------------------------------- Kenya flag
def kenya_flag():
    im, d = base("THE NATIONAL FLAG OF KENYA")
    x0, y0, x1, y1 = 220, 170, 980, 640
    h = (y1 - y0) // 3
    d.rectangle((x0, y0, x1, y0 + h), fill=(20, 20, 20))
    d.rectangle((x0, y0 + h, x1, y0 + 2*h), fill=(178, 34, 34))
    d.rectangle((x0, y0 + 2*h, x1, y1), fill=(20, 110, 50))
    # white fimbriation
    d.rectangle((x0, y0 + h - 12, x1, y0 + h + 12), fill=WHITE)
    d.rectangle((x0, y0 + 2*h - 12, x1, y0 + 2*h + 12), fill=WHITE)
    d.rectangle((x0, y0, x1, y1), outline=(200, 200, 200), width=3)
    # simplified Maasai shield
    cx, cy = (x0 + x1)//2, (y0 + y1)//2
    d.ellipse((cx-70, cy-150, cx+70, cy+150), fill=(150, 22, 22), outline=WHITE, width=6)
    d.ellipse((cx-18, cy-90, cx+18, cy+90), fill=(240, 240, 240))
    for dy in (-60, 0, 60):
        d.ellipse((cx-8, cy+dy-8, cx+8, cy+dy+8), fill=(150, 22, 22))
    # colour meaning callouts
    f = font(OSWALD, 28)
    items = [
        ((150, 235), "BLACK — the people", (x0+40, y0+30)),
        ((150, 390), "RED — the struggle for freedom", (x0+40, y0+h+30)),
        ((150, 545), "GREEN — natural wealth", (x0+40, y0+2*h+30)),
        ((1000, 235), "WHITE — peace", (x1-230, y0+30)),
    ]
    for (tx, ty), label, _ in items:
        d.text((tx, ty), label, font=f, fill=AMBER if "WHITE" not in label else WHITE)
    note_bar(d, "Every colour of the flag carries a meaning — learn them together.")
    im.save(OUT / "kenya-flag.png")


# ------------------------------------------------------- extracted diagrams
def extract_africa():
    src = Image.open(SRC / "image5.png").convert("RGB")
    scale = 3
    im = src.resize((src.width*scale, src.height*scale), Image.LANCZOS)
    im.save(OUT / "africa-features.png")


def extract_earth_structure():
    src = Image.open(SRC / "image6.jpeg").convert("RGB")
    scale = 2
    im = src.resize((src.width*scale, src.height*scale), Image.LANCZOS)
    im.save(OUT / "earth-structure.png")


def solar_system():
    # annotate the extracted solar system diagram with fresh E/F labels
    src = Image.open(SRC / "image7.jpeg").convert("RGB")
    im = src.resize((src.width*2, src.height*2), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = font(ANTON, 54)
    # sun is the large yellow object right-centre of the original diagram
    w, h = im.size
    # E label near the sun (yellow, right side)
    sx, sy = int(w*0.66), int(h*0.28)
    d.ellipse((sx-46, sy-46, sx+46, sy+46), fill=(255, 215, 0))
    d.text((sx-16, sy-30), "E", font=f, fill=(20, 20, 20))
    # F label near the small rocky object on the far right edge
    fx, fy = int(w*0.93), int(h*0.42)
    d.ellipse((fx-46, fy-46, fx+46, fy+46), fill=(255, 255, 255))
    d.text((fx-16, fy-30), "F", font=f, fill=(20, 20, 20))
    im.save(OUT / "solar-system.png")


def instruments():
    # composite wind vane (A) + rain gauge (B) into one labelled diagram
    wv = Image.open(SRC / "image8.jpeg").convert("RGB")
    rg = Image.open(SRC / "image9.jpeg").convert("RGB")
    im = Image.new("RGB", (1000, 620), WHITE)
    d = ImageDraw.Draw(im)
    wv = wv.resize((int(wv.width*2.2), int(wv.height*2.2)), Image.LANCZOS)
    wv.thumbnail((440, 530), Image.LANCZOS)
    rg = rg.resize((int(rg.width*2.8), int(rg.height*2.8)), Image.LANCZOS)
    rg.thumbnail((420, 530), Image.LANCZOS)
    im.paste(wv, (60, 70))
    im.paste(rg, (560, 70))
    f = font(ANTON, 64)
    d.ellipse((30, 20, 110, 100), fill=(13, 45, 84))
    d.text((56, 34), "A", font=f, fill=WHITE)
    d.ellipse((520, 20, 600, 100), fill=(13, 45, 84))
    d.text((546, 34), "B", font=f, fill=WHITE)
    d.rectangle((0, 0, 999, 619), outline=(180, 180, 180), width=3)
    im.save(OUT / "weather-instruments-g7.png")


# ------------------------------------------------------- simple styled panels
def two_panel(filename, title, left_title, left_lines, right_title, right_lines, note):
    im, d = base(title)
    f_h = font(ANTON, 40)
    f_b = font(OSWALD, 30)
    for x0, t, lines in [(60, left_title, left_lines), (620, right_title, right_lines)]:
        d.rounded_rectangle((x0, 170, x0+520, 660), radius=22, fill=PANEL)
        d.text((x0+30, 196), t.upper(), font=f_h, fill=(255, 215, 0))
        yy = 280
        for line in lines:
            wrapped = wrap(d, line, f_b, 460)
            for wl in wrapped:
                d.text((x0+34, yy), wl, font=f_b, fill=WHITE)
                yy += 40
            yy += 22
    note_bar(d, note, y=730)
    im.save(OUT / filename)


def build_all():
    kwea_map()
    kenya_flag()
    extract_africa()
    extract_earth_structure()
    solar_system()
    instruments()

    central_network("kenya-neighbours.png", "KENYA AND HER NEIGHBOURS", "KENYA",
                    ["Uganda — West", "Tanzania — South", "Ethiopia — North", "Somalia — East", "South Sudan — North West"],
                    "Five countries share a border with Kenya.")
    central_network("currency-security.png", "CURRENCY SECURITY FEATURES", "GENUINE NOTE",
                    ["Watermark image", "Security thread", "See-through register", "Raised print texture", "Colour-shifting ink"],
                    "Hold the note up to the light to find the watermark.")
    central_network("law-order.png", "KEEPING PEACE IN KENYA", "LAW + ORDER",
                    ["National Police Service", "Maintain law and order", "Protect life and property", "Keep internal peace"],
                    "The police handle internal security; the military defends against external attack.")
    central_network("democracy-ballot.png", "WHAT DEMOCRACY MEANS", "DEMOCRACY",
                    ["Power belongs to the people", "Free and fair elections", "Citizens participate in decisions", "Leaders are accountable"],
                    "Demos means people; kratos means rule — rule by the people.")
    central_network("pastoralism-diagram.png", "WHY PASTORALISM IN DRY AREAS", "PASTORALISM",
                    ["Low unreliable rainfall", "Crop farming is difficult", "Livestock survive dry conditions", "Cattle, goats, sheep, camels"],
                    "The environment shapes how communities earn a living.")
    central_network("map-types.png", "THREE TYPES OF MAPS", "MAPS",
                    ["Sketch maps — simple drawings", "Atlas maps — collections in books", "Topographical maps — detailed features"],
                    "Remember the trio: sketch, atlas, topographical.")
    central_network("weather-station.png", "SITING A WEATHER STATION", "OPEN SPACE",
                    ["Open place — free air flow", "Level ground", "Away from buildings", "Away from trees", "Secure accessible area"],
                    "Buildings and trees block wind and rain — they ruin the readings.")
    central_network("fieldwork-methods.png", "FIELDWORK METHODS", "FIELDWORK",
                    ["Collect: observation", "Collect: interviews", "Collect: questionnaires", "Present: tables", "Present: graphs and charts"],
                    "Collect first; present afterwards — do not mix the two stages.")
    central_network("oral-traditions.png", "ORAL TRADITIONS", "WORD OF MOUTH",
                    ["Passed between generations", "Preserves culture and customs", "No equipment needed", "Captures unwritten events"],
                    "Stories, songs, proverbs and praise poems carry history forward.")
    central_network("kongo-kingdom.png", "THE KINGDOM OF KONGO", "MANIKONGO",
                    ["Led the kingdom", "Settled disputes", "Controlled trade", "Protected the kingdom"],
                    "Civil wars, the slave trade and European invasion brought decline.")
    central_network("egypt-pyramids.png", "ANCIENT EGYPT — GIFT OF THE NILE", "THE NILE",
                    ["Pyramids — royal tombs", "Hieroglyphics writing", "Irrigation farming", "Mathematics and medicine"],
                    "Only the Nile supported Ancient Egypt — Tigris and Euphrates belong to Mesopotamia.")

    # passing star theory sequence diagram
    im, d = base("THE PASSING STAR THEORY")
    steps = [("1", "A large star passes very close to the Sun"),
             ("2", "Gravity pulls hot gases out of the Sun"),
             ("3", "The gases cool down and condense"),
             ("4", "Planets form — including the Earth")]
    y = 230
    f_n = font(ANTON, 54)
    f_t = font(OSWALD, 32)
    for num, text in steps:
        d.ellipse((90, y, 180, y+82), fill=GREEN)
        d.text((118 - d.textlength(num, font=f_n)/2 + 15, y+12), num, font=f_n, fill=WHITE)
        d.rounded_rectangle((210, y-6, 1120, y+88), radius=18, fill=PANEL)
        lines = wrap(d, text, f_t, 860)
        yy = y + 44 - 20*len(lines)
        for line in lines:
            d.text((250, yy), line, font=f_t, fill=WHITE)
            yy += 40
        y += 118
    note_bar(d, "Tell it as a story: star passes — gases pulled — gases cool — planets form.", y=740)
    im.save(OUT / "passing-star.png")

    # intro collage: grid of key diagrams
    tiles = []
    for p in ["africa-features.png", "kenya-flag.png", "solar-system.png", "earth-structure.png"]:
        t = Image.open(OUT / p).convert("RGB")
        t.thumbnail((560, 380), Image.LANCZOS)
        tiles.append(t)
    collage = Image.new("RGB", (1200, 800), NAVY)
    positions = [(20, 20), (620, 20), (20, 410), (620, 410)]
    for t, pos in zip(tiles, positions):
        x, y = pos
        collage.paste(t, (x + (560-t.width)//2, y + (370-t.height)//2))
    d = ImageDraw.Draw(collage)
    d.rectangle((0, 376, 1200, 424), fill=GREEN)
    f = font(ANTON, 44)
    label = "GRADE 7 SOCIAL STUDIES"
    d.text((600 - d.textlength(label, font=f)/2, 330), label, font=f, fill=WHITE)
    collage.save(OUT / "grade7-social-collage.jpg", quality=90)

    print("media files:", len(list(OUT.iterdir())))


if __name__ == "__main__":
    build_all()
