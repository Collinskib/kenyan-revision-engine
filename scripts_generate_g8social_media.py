"""Generate original educational diagrams for the Grade 8 Social Studies production."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path("data/g8social/media")
OUT.mkdir(parents=True, exist_ok=True)
ANTON = "assets/fonts/Anton-Regular.ttf"
OSWALD = "assets/fonts/Oswald-Bold.ttf"
NAVY = (9, 24, 48)
PANEL = (16, 49, 91)
GREEN = (22, 163, 74)
BLUE = (55, 174, 240)
AMBER = (245, 158, 11)
WHITE = (255, 255, 255)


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


def central_network(filename, title, center, nodes, note):
    im, d = base(title)
    cx, cy = 600, 430
    coords = [(200, 250), (1000, 250), (200, 610), (1000, 610), (600, 230), (600, 645)]
    d.ellipse((430, 260, 770, 600), fill=GREEN)
    f = font(ANTON, 48)
    lines = wrap(d, center.upper(), f, 300)
    yy = 430 - 29 * len(lines)
    for line in lines:
        d.text((cx - d.textlength(line, font=f)/2, yy), line, font=f, fill=WHITE)
        yy += 58
    boxes = []
    for i, node in enumerate(nodes[:6]):
        x, y = coords[i]
        boxes.append((pill_node(d, (x, y), node), (x, y)))
    for box, (x, y) in boxes:
        x1, y1, x2, y2 = box
        edge_x = x1 if x < cx else x2
        edge_y = min(max(y, y1), y2)
        d.line((edge_x, edge_y, cx, cy), fill=BLUE, width=7)
    nf = font(OSWALD, 30)
    lines = wrap(d, note, nf, 1040)
    yy = 710 - 34 * len(lines)
    for line in lines:
        d.text((600 - d.textlength(line, font=nf)/2, yy), line, font=nf, fill=AMBER)
        yy += 34
    im.save(OUT / filename)


def sequence(filename, title, steps, note):
    im, d = base(title)
    y = 270
    positions = [(150, y), (370, y), (590, y), (810, y), (1030, y)]
    for i, (step, (x, yy)) in enumerate(zip(steps, positions), 1):
        d.ellipse((x-55, yy-55, x+55, yy+55), fill=GREEN)
        fnum = font(ANTON, 52)
        num = str(i)
        d.text((x-d.textlength(num, font=fnum)/2, yy-29), num, font=fnum, fill=WHITE)
        if i < len(positions):
            d.line((x+60, yy, positions[i][0]-60, yy), fill=BLUE, width=9)
        pf = font(OSWALD, 25)
        lines = wrap(d, step.upper(), pf, 190)
        ty = yy + 78
        for line in lines:
            d.text((x-d.textlength(line, font=pf)/2, ty), line, font=pf, fill=WHITE)
            ty += 31
    nf = font(OSWALD, 32)
    lines = wrap(d, note, nf, 1000)
    yy = 620
    for line in lines:
        d.text((600-d.textlength(line, font=nf)/2, yy), line, font=nf, fill=AMBER)
        yy += 38
    im.save(OUT / filename)


def comparison(filename, title, left_title, left_items, right_title, right_items, note):
    im, d = base(title)
    for x0, x1, heading, items, color in [
        (60, 570, left_title, left_items, BLUE),
        (630, 1140, right_title, right_items, GREEN),
    ]:
        d.rounded_rectangle((x0, 170, x1, 610), radius=22, fill=(15, 45, 82), outline=color, width=5)
        hf = font(ANTON, 42)
        d.text(((x0+x1)/2 - d.textlength(heading.upper(), font=hf)/2, 205), heading.upper(), font=hf, fill=color)
        bf = font(OSWALD, 29)
        yy = 292
        for item in items:
            lines = wrap(d, "• " + item, bf, 430)
            for line in lines:
                d.text((x0+38, yy), line, font=bf, fill=WHITE)
                yy += 36
            yy += 12
    nf = font(OSWALD, 31)
    lines = wrap(d, note, nf, 1050)
    yy = 670
    for line in lines:
        d.text((600-d.textlength(line, font=nf)/2, yy), line, font=nf, fill=AMBER)
        yy += 38
    im.save(OUT / filename)


def collage():
    im, d = base("GRADE 8 SOCIAL STUDIES")
    tiles = [
        ("WIND VANE", OUT / "wind-vane.jpeg", (60, 175, 530, 470)),
        ("SHADOOF", OUT / "shadoof.jpeg", (640, 175, 1110, 470)),
        ("MAP SKILLS", OUT / "africa-map.png", (60, 505, 530, 765)),
        ("HUMAN ORIGINS", OUT / "early-humans-timeline.png", (640, 505, 1110, 765)),
    ]
    lf = font(OSWALD, 25)
    for label, path, box in tiles:
        x1, y1, x2, y2 = box
        src = Image.open(path).convert("RGB")
        src.thumbnail((x2-x1-18, y2-y1-54), Image.LANCZOS)
        d.rounded_rectangle(box, radius=12, fill=(245, 248, 250), outline=GREEN, width=5)
        px = x1 + (x2-x1-src.width)//2
        py = y1 + 12
        im.paste(src, (px, py))
        d.text((x1+18, y2-38), label, font=lf, fill=NAVY)
    im.save(OUT / "grade8-social-collage.jpg", quality=93)


central_network("personal-values.png", "PERSONAL VALUES", "CHARACTER",
    ["honesty", "respect", "responsibility", "self-control", "integrity", "hard work"],
    "Values guide choices even when nobody is watching.")
central_network("migration-push-pull.png", "WHY PEOPLE MIGRATE", "MIGRATION",
    ["better jobs", "education", "conflict", "social services", "disasters", "family reunion"],
    "Migration usually combines push factors and pull factors.")
central_network("swahili-culture.png", "SWAHILI COASTAL CULTURE", "SWAHILI",
    ["coastal trade", "Islam", "intermarriage", "new language", "fishing", "town growth"],
    "Contact with traders changed language, religion and customs.")
central_network("healthy-relationships.png", "HEALTHY RELATIONSHIPS", "RESPECT",
    ["trust", "communication", "support", "safety", "cooperation", "honesty"],
    "Constant conflict is a warning sign, not a benefit.")
central_network("historical-evidence.png", "SOURCES OF HISTORY", "EVIDENCE",
    ["artefacts", "oral tradition", "written records", "archaeology", "interviews", "cultural remains"],
    "Primary sources come directly from the period being studied.")
central_network("earth-rotation.png", "EARTH MOVEMENTS", "EARTH",
    ["rotation causes day and night", "revolution causes seasons", "24-hour spin", "one-year orbit"],
    "Do not confuse rotation with revolution.")
central_network("trans-saharan-trade.png", "TRANS-SAHARAN TRADE", "TRADE",
    ["gold from West Africa", "salt from the desert", "camels", "caravans", "slaves", "towns grew"],
    "Gold was the key commodity moving north from West Africa.")
sequence("community-project-steps.png", "COMMUNITY SERVICE PROJECT",
    ["identify problem", "set objectives", "plan tasks", "mobilize resources", "act and evaluate"],
    "Monitoring tells you whether the plan is actually working.")
comparison("primary-secondary-sources.png", "PRIMARY OR SECONDARY?",
    "PRIMARY", ["artefact", "eyewitness interview", "original photograph", "oral testimony"],
    "SECONDARY", ["textbook", "documentary", "encyclopedia", "later biography"],
    "Ask: is this direct evidence or someone else's interpretation?")
sequence("time-zones-east.png", "LONGITUDE AND TIME",
    ["Accra 0°", "9:00 p.m.", "15° = 1 hour", "30°E = +2 hours", "11:00 p.m."],
    "Moving east means adding time: Accra 9 p.m. becomes Kampala 11 p.m.")
collage()
print("generated grade 8 social diagrams")

# Additional locally accurate replacements for weak stock results.
def west_africa_colonies():
    im, d = base('WEST AFRICAN COLONIAL POWERS')
    regions = [('SENEGAL','FRANCE',BLUE),('IVORY COAST','FRANCE',BLUE),('MALI','FRANCE',BLUE),('SIERRA LEONE','BRITAIN',(210,80,50))]
    f = font(ANTON,39); sf = font(OSWALD,28)
    x_positions = [130,390,650,930]
    for (name,power,col),x in zip(regions,x_positions):
        d.rounded_rectangle((x-95,220,x+125,500),radius=18,fill=(16,49,91),outline=col,width=6)
        lines = wrap(d,name,f,190); yy=260
        for line in lines:
            d.text((x+15-d.textlength(line,font=f)/2,yy),line,font=f,fill=WHITE);yy+=46
        d.text((x+15-d.textlength(power,font=sf)/2,405),power,font=sf,fill=col)
    nf=font(OSWALD,31); note='Three are former French colonies; Sierra Leone was British.'
    d.text((600-d.textlength(note,font=nf)/2,650),note,font=nf,fill=AMBER)
    im.save(OUT/'west-africa-colonies.png')


def shadoof_parts():
    im,d=base('HOW A SHADOOF WORKS')
    d.line((250,540,760,290),fill=(170,115,60),width=18)
    d.line((500,300,500,650),fill=(110,75,45),width=24)
    d.line((250,540,250,675),fill=BLUE,width=8)
    d.rectangle((210,672,292,742),fill=(45,145,220))
    d.ellipse((730,250,830,340),fill=(120,80,45))
    d.line((600,410,600,610),fill=(170,115,60),width=10)
    labels=[('LONG LEVER',(405,240),BLUE),('COUNTERWEIGHT',(675,190),AMBER),('BUCKET',(120,700),BLUE),('SUPPORT POST',(505,715),WHITE)]
    lf=font(OSWALD,27)
    for text,(x,y),col in labels:
        d.rounded_rectangle((x,y,x+230,y+45),radius=10,fill=(15,45,82),outline=col,width=3)
        d.text((x+115-d.textlength(text,font=lf)/2,y+8),text,font=lf,fill=col)
    nf=font(OSWALD,30);note='The counterweight helps lift water using leverage.'
    d.text((600-d.textlength(note,font=nf)/2,630),note,font=nf,fill=AMBER)
    im.save(OUT/'shadoof-parts.png')


def congo_berlin():
    im,d=base('BERLIN CONFERENCE: CONGO RIVER')
    d.ellipse((330,190,760,650),fill=(50,125,80),outline=WHITE,width=4)
    d.line((430,370,520,405,580,455,675,470),fill=(60,180,245),width=16)
    d.ellipse((555,435,605,485),fill=(60,180,245))
    lf=font(OSWALD,28)
    d.text((628,408),'CONGO',font=lf,fill=(60,180,245))
    d.text((628,442),'RIVER',font=lf,fill=(60,180,245))
    d.rounded_rectangle((790,245,1135,430),radius=18,fill=(15,45,82),outline=AMBER,width=4)
    lines=['1884–1885','European powers','navigation rules','colonial claims']
    yy=275
    for line in lines:
        d.text((815,yy),line,font=font(OSWALD,31),fill=WHITE);yy+=39
    nf=font(OSWALD,31);note='Key exam fact: the Congo was opened to navigation by all nations.'
    lines=wrap(d,note,nf,1050);yy=675
    for line in lines:
        d.text((600-d.textlength(line,font=nf)/2,yy),line,font=nf,fill=AMBER);yy+=38
    im.save(OUT/'congo-berlin.png')


west_africa_colonies()
shadoof_parts()
congo_berlin()
