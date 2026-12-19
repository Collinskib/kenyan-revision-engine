"""Branded thumbnail generator for format videos (CBC explainer hub).

Follows the verified winner rules from AGENTS.md: huge Anton display type with thick
stroke, yellow/white/green on dark saturated navy, exam-context badges, restraint.
Since format videos are original explainers (not paper walkthroughs), the brand's
characters replace the paper-screenshot authenticity signal.

Usage:
    python tools/format_thumbnail.py data/<key>/scenes-script.json \
        --out data/<key>/thumbnail.png [--topic-record content/topic-records/<key>.json]
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
REPO = Path(__file__).resolve().parent.parent
ANTON = REPO / "assets/fonts/Anton-Regular.ttf"
CHARS = REPO / "remotion/public/characters"
NAVY = (11, 30, 51)
GREEN = (22, 163, 74)
AMBER = (245, 158, 11)
YELLOW = (255, 215, 0)
WHITE = (255, 255, 255)
RED = (220, 38, 38)
LIGHT_GREEN = (74, 222, 128)


def stroke_text(draw, pos, text, fnt, fill, stroke, sw):
    x, y = pos
    for dx in range(-sw, sw + 1):
        for dy in range(-sw, sw + 1):
            if dx * dx + dy * dy <= sw * sw:
                draw.text((x + dx, y + dy), text, font=fnt, fill=stroke)
    draw.text((x, y), text, font=fnt, fill=fill)


def fit_font(text, max_width, start_size):
    size = start_size
    while size > 30:
        fnt = ImageFont.truetype(str(ANTON), size)
        if fnt.getlength(text) <= max_width:
            return fnt
        size -= 4
    return ImageFont.truetype(str(ANTON), 30)


def topic_lines(topic):
    """Split a topic into at most 3 punchy lines, longest words first."""
    words = topic.upper().split()
    # drop filler words that waste thumbnail space
    filler = {"IN", "THE", "OF", "AND", "FOR", "A", "AN", "WITH", "ON", "TO"}
    core = [w for w in words if w not in filler] or words
    if len(core) == 1:
        return [core[0]]
    if len(core) == 2:
        return core
    # balance into 2-3 lines
    if len(core) == 3:
        # lead keyword alone, then the qualifier pair — reads punchier at small sizes
        return [core[0], " ".join(core[1:])]
    if len(core) == 4:
        return [" ".join(core[:2]), " ".join(core[2:])]
    third = len(core) // 3
    return [" ".join(core[:third]), " ".join(core[third:2 * third]), " ".join(core[2 * third:])][:3]


def build(meta, out_path, learner_sprite="kuku-body-neutral.png", teacher_sprite="professor_worm-neutral.png"):
    img = Image.new("RGB", (W, H), NAVY)
    # green glow gradient
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(H):
        r = int(20 + 30 * i / H)
        gd.line([(0, i), (W, i)], fill=(6, r + 30, 30))
    img = Image.blend(img, glow, 0.55)

    # diagonal accent streaks
    streak = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(streak)
    sd.polygon([(0, H), (420, 0), (520, 0), (100, H)], fill=(22, 163, 74, 40))
    sd.polygon([(0, H), (520, 0), (560, 0), (140, H)], fill=(245, 158, 11, 28))
    img = Image.alpha_composite(img.convert("RGBA"), streak).convert("RGB")
    draw = ImageDraw.Draw(img)

    # right side: characters — learner front, teacher peeking behind
    learner_w = 430
    try:
        learner = Image.open(CHARS / learner_sprite).convert("RGBA")
        learner = learner.resize((learner_w, int(learner.height * learner_w / learner.width)), Image.LANCZOS)
        img.paste(learner, (W - learner_w - 30, H - learner.height - 16), learner)
    except Exception as exc:
        print(f"warning: learner sprite skipped: {exc}")
    try:
        # teacher in front-left of the learner, smaller — both heads must be visible
        teacher = Image.open(CHARS / teacher_sprite).convert("RGBA")
        tw = 260
        teacher = teacher.resize((tw, int(teacher.height * tw / teacher.width)), Image.LANCZOS)
        img.paste(teacher, (W - learner_w - tw + 90, H - teacher.height - 6), teacher)
    except Exception as exc:
        print(f"warning: teacher sprite skipped: {exc}")
    draw = ImageDraw.Draw(img)

    # main text stack, left side — the type IS the thumbnail
    lines = topic_lines(meta.get("topic", "CBC EXPLAINED"))
    colors = [YELLOW, WHITE, LIGHT_GREEN]
    x = 48
    y = 110
    max_width = 660
    for i, line in enumerate(lines[:3]):
        fnt = fit_font(line, max_width, 108 if i == 0 else 96)
        stroke_text(draw, (x, y), line, fnt, colors[i % len(colors)], (0, 0, 0), 5)
        y += fnt.size + 18

    # "EXPLAINED" ribbon under the stack
    rf = ImageFont.truetype(str(ANTON), 44)
    ribbon_w = int(rf.getlength("EXPLAINED")) + 44
    draw.rounded_rectangle((x, y + 6, x + ribbon_w, y + 66), radius=10, fill=RED)
    draw.text((x + 20, y + 14), "EXPLAINED", font=rf, fill=WHITE)

    # curiosity tag: a tilted price-tag with the hook, fills dead space and earns the click
    hook = meta.get("thumbnail_hook") or meta.get("hook")
    if hook:
        tag = Image.new("RGBA", (560, 150), (0, 0, 0, 0))
        td = ImageDraw.Draw(tag)
        td.polygon([(30, 10), (530, 10), (556, 75), (530, 140), (30, 140)], fill=(255, 255, 255, 255))
        td.polygon([(30, 10), (530, 10), (556, 75), (530, 140), (30, 140)], outline=AMBER, width=6)
        td.ellipse((48, 62, 74, 88), fill=NAVY)
        tf = fit_font(hook.upper(), 420, 62)
        twid = tf.getlength(hook.upper())
        td.text((90 + (420 - twid) // 2, 75 - tf.size // 2 - 8), hook.upper(), font=tf, fill=NAVY)
        tag = tag.rotate(-7, expand=True, resample=Image.BICUBIC)
        img.paste(tag, (430, 400), tag)
        draw = ImageDraw.Draw(img)

    # bottom badges: grade, subject, CBC
    bf = ImageFont.truetype(str(ANTON), 34)
    bx = x
    by = 610
    badges = []
    if meta.get("grade"):
        badges.append((meta["grade"].upper(), RED))
    if meta.get("subject"):
        badges.append((meta["subject"].upper(), GREEN))
    badges.append(("CBC", AMBER))
    for label, color in badges:
        tw = int(bf.getlength(label)) + 36
        draw.rounded_rectangle((bx, by, bx + tw, by + 56), radius=10, fill=color)
        draw.text((bx + 18, by + 10), label, font=bf, fill=WHITE if color != AMBER else NAVY)
        bx += tw + 14

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script", help="scenes-script.json path")
    ap.add_argument("--out", required=True)
    ap.add_argument("--hook", default=None, help="short curiosity text for the price-tag, e.g. '20% OFF!'")
    args = ap.parse_args()
    meta = json.loads(Path(args.script).read_text()).get("meta", {})
    if args.hook:
        meta["thumbnail_hook"] = args.hook
    out = build(meta, args.out)
    # legibility self-check at YouTube sidebar size
    small = Image.open(out).resize((320, 180))
    small_path = out.with_suffix(".preview-320.jpg")
    small.save(small_path, quality=90)
    print(f"thumbnail: {out}")
    print(f"320px legibility preview: {small_path}")


if __name__ == "__main__":
    main()
