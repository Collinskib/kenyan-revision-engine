#!/usr/bin/env python3
"""Export transparent character sprite PNGs for the Remotion renderer."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from revision_engine.cartoonplay import CHARACTER_DRAWERS  # noqa: E402

OUT = ROOT / "remotion" / "public" / "characters"


def draw_kuku_wing() -> Image.Image:
    im = Image.new("RGBA", (280, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((102, 132, 169, 225), fill=(234, 219, 177, 255), outline=(117, 90, 52, 230), width=4)
    return im


def draw_kuku_body(mouth=False, blink=False, emotion="neutral") -> Image.Image:
    from revision_engine.cartoonplay import INK, WHITE

    im = Image.new("RGBA", (280, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((42, 104, 202, 260), fill=(246, 239, 209, 255), outline=(117, 90, 52, 255), width=5)
    d.polygon([(61, 138), (15, 106), (39, 167)], fill=(225, 211, 170, 255), outline=(117, 90, 52, 255))
    d.ellipse((135, 52, 229, 156), fill=(250, 244, 220, 255), outline=(117, 90, 52, 255), width=5)
    d.polygon([(222, 98), (266, 116), (220, 134)], fill=(239, 153, 45, 255), outline=(142, 82, 24, 255))
    if mouth:
        d.polygon([(220, 126), (258, 151), (214, 151)], fill=(174, 77, 35, 255))
    d.ellipse((172, 38, 190, 65), fill=(213, 48, 48, 255))
    d.ellipse((188, 29, 207, 64), fill=(213, 48, 48, 255))
    d.ellipse((203, 42, 220, 69), fill=(213, 48, 48, 255))
    eye = (190, 98)
    if emotion == "shocked":
        d.ellipse((eye[0]-18, eye[1]-18, eye[0]+18, eye[1]+18), fill=WHITE+(255,), outline=(117, 90, 52, 255), width=3)
        d.ellipse((eye[0]-5, eye[1]-6, eye[0]+7, eye[1]+7), fill=INK+(255,))
        d.ellipse((222, 128, 250, 154), fill=(127, 48, 34, 255), outline=(93, 35, 27, 255), width=2)
    elif blink:
        d.line((eye[0]-10, eye[1], eye[0]+10, eye[1]), fill=INK+(255,), width=4)
    else:
        d.ellipse((eye[0]-13, eye[1]-13, eye[0]+13, eye[1]+13), fill=WHITE+(255,))
        d.ellipse((eye[0]-4, eye[1]-5, eye[0]+5, eye[1]+6), fill=INK+(255,))
    d.line((104, 255, 91, 289), fill=(220, 132, 42, 255), width=7)
    d.line((153, 255, 166, 289), fill=(220, 132, 42, 255), width=7)
    d.line((78, 289, 111, 289), fill=(220, 132, 42, 255), width=6)
    d.line((153, 289, 186, 289), fill=(220, 132, 42, 255), width=6)
    return im


VARIANTS = {
    "beka": [("neutral", False, False, "neutral"), ("talk", True, False, "neutral"), ("blink", False, True, "neutral"), ("shocked", False, False, "shocked")],
    "mama_soil": [("neutral", False, False, "neutral"), ("talk", True, False, "neutral"), ("blink", False, True, "neutral"), ("worried", False, False, "worried"), ("worried-talk", True, False, "worried")],
    "professor_worm": [("neutral", False, False, "neutral"), ("talk", True, False, "neutral"), ("blink", False, True, "neutral")],
    "kuku": [("neutral", False, False, "neutral"), ("talk", True, False, "neutral"), ("blink", False, True, "neutral"), ("shocked", False, False, "shocked")],
}


# characters owned by tools/character_forge.py (professional OpenMoji art) — the
# PIL drawers must never overwrite them. Their legacy files stay committed for the
# older compositions that reference them.
FORGE_OWNED = {"professor_worm", "mama_soil", "kuku", "beka"}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for character, variants in VARIANTS.items():
        if character in FORGE_OWNED:
            continue
        drawer = CHARACTER_DRAWERS[character]
        for label, mouth, blink, emotion in variants:
            target = OUT / f"{character}-{label}.png"
            drawer(mouth=mouth, blink=blink, emotion=emotion).save(target)
            count += 1
    # legacy kuku wing/body sprites are committed source files — not regenerated
    # (the format renderer uses the forged standard kuku sprites now)
    print(f"exported {count} character sprites to {OUT}")


if __name__ == "__main__":
    main()
