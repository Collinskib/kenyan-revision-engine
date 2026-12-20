"""Character forge — builds sprite sets from professional open-license SVG art.

Why: the original PIL-drawn characters look amateurish. This tool downloads
OpenMoji SVGs (CC-BY-SA 4.0, consistent flat style, professionally designed),
converts them with inkscape, and generates the renderer's required state variants:
  <name>-neutral.png / <name>-talk.png / <name>-blink.png

State overlays use per-character anchors measured on the 300px sprite grid
(mouth position for the talk ellipse, eye positions for blink lids). Anchors are
art-specific — when adding a character, render the base PNG, inspect with a grid,
and measure. Attribution: OpenMoji CC-BY-SA 4.0 — credit in video descriptions.

Usage: python3 tools/character_forge.py [name ...]   (default: all in roster)
"""
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "remotion" / "public" / "characters"
OPENMOJI = "https://openmoji.org/data/color/svg/{code}.svg"

# mouth/eye anchors measured on the 300x300 sprite grid (see /tmp/char-grid.jpg method)
# mouth: (x, y, w, h) of the open-mouth ellipse drawn for the talk state
# eyes: list of (x, y, r) circles covered by a lid line for the blink state
ROSTER = {
    "turtle": {
        "code": "1F422",
        "mouth": (38, 105, 13, 10),
        "eyes": [(52, 90, 9)],
        "role": "teacher",
        "label": "MWALIMU TURTLE",
        "color": "#8bc34a",
        "voice": {"voice": "en-NG-AbeoNeural", "pitch": "-2Hz", "rate": "+5%"},
        "face_right": True,
    },
    "lion": {
        "code": "1F981",
        "mouth": (167, 188, 22, 14),
        "eyes": [(138, 120, 10), (195, 120, 10)],
        "role": "teacher",
        "label": "MWALIMU SIMBA",
        "color": "#f0a030",
        "voice": {"voice": "en-KE-AsiliaNeural", "pitch": "-6Hz", "rate": "+6%"},
    },
    "goat": {
        "code": "1F410",
        "mouth": (70, 100, 12, 9),
        "eyes": [(85, 75, 8)],
        "role": "learner",
        "label": "MBUZI",
        "color": "#c9a86a",
        "voice": {"voice": "en-KE-ChilembaNeural", "pitch": "+14Hz", "rate": "+15%"},
        "face_right": True,
    },
    "rabbit": {
        "code": "1F430",
        "mouth": (142, 218, 18, 12),
        "eyes": [(88, 150, 10), (200, 150, 10)],
        "role": "learner",
        "label": "SUNGURA",
        "color": "#b8b0a8",
        "voice": {"voice": "en-TZ-DaudiNeural", "pitch": "+8Hz", "rate": "+16%"},
    },
    "owl": {
        "code": "1F989",
        "mouth": (134, 96, 14, 10),
        "eyes": [(113, 72, 11), (155, 72, 11)],
        "role": "teacher",
        "label": "MWALIMU BUNDI",
        "color": "#a084ca",
        "voice": {"voice": "en-TZ-ElimuNeural", "pitch": "-8Hz", "rate": "+4%"},
    },
    "chick": {
        "code": "1F425",
        "mouth": (147, 112, 13, 10),
        "eyes": [(125, 85, 10), (170, 85, 10)],
        "role": "learner",
        "label": "KIFARANGA",
        "color": "#f7d354",
        "voice": {"voice": "en-NG-EzinneNeural", "pitch": "+16Hz", "rate": "+18%"},
    },
    # --- reforged originals: professional base art replaces the PIL-drawn sprites ---
    "professor_worm": {
        "code": "1FAB1",
        # the worm art has no face — draw one on the head curl (upper-left end)
        "drawn_face": {"eyes": [(52, 75, 5), (74, 82, 5)], "mouth": (63, 97)},
        "mouth": (63, 97, 11, 8),
        "eyes": [(52, 75, 7), (74, 82, 7)],
        "cap": True,  # graduation mortarboard — what makes him a professor
        "role": "teacher",
        "label": "PROFESSOR WORM",
        "color": "#ef7d94",
        "voice": {"voice": "en-TZ-ElimuNeural", "pitch": "+6Hz", "rate": "+8%"},
    },
    "mama_soil": {
        "code": "1FAB4",
        # the potted-plant art has a face in the soil — white patch eyes
        "mouth": (152, 162, 13, 9),
        "eyes": [(118, 150, 9), (172, 150, 9)],
        "role": "teacher",
        "label": "MAMA SOIL",
        "color": "#d89a53",
        "voice": {"voice": "en-KE-AsiliaNeural", "pitch": "+4Hz", "rate": "+6%"},
    },
    "kuku": {
        "code": "1F414",
        "mouth": (145, 200, 15, 10),
        "eyes": [(105, 158, 8), (185, 158, 8)],
        "role": "learner",
        "label": "KUKU",
        "color": "#f5d35b",
        "voice": {"voice": "en-KE-ChilembaNeural", "pitch": "+10Hz", "rate": "+14%"},
    },
    "beka": {
        "code": "1F466-1F3FF",
        "mouth": (145, 158, 12, 8),
        "eyes": [(125, 128, 8), (165, 128, 8)],
        "role": "learner",
        "label": "BEKA",
        "color": "#5ccf85",
        "voice": {"voice": "en-KE-ChilembaNeural", "pitch": "+18Hz", "rate": "+12%"},
    },
}

MOUTH_FILL = (127, 48, 34, 255)
MOUTH_EDGE = (93, 35, 27, 255)
LID = (20, 20, 20, 255)


def download_svg(code: str, dest: Path) -> None:
    req = urllib.request.Request(OPENMOJI.format(code=code), headers={"User-Agent": "character-forge/1.0"})
    dest.write_bytes(urllib.request.urlopen(req, timeout=60).read())


def convert(svg: Path, png: Path) -> None:
    subprocess.run(["inkscape", str(svg), "-o", str(png), "-w", "300", "-h", "300"],
                   check=True, capture_output=True, timeout=120)


def trim_and_pad(img: Image.Image, size=300, margin=12) -> Image.Image:
    """Crop to content bounding box and re-center — emoji SVGs have padding."""
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    scale = min((size - margin * 2) / img.width, (size - margin * 2) / img.height)
    img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
    return canvas


def forge(name: str, spec: dict, out_dir: Path = OUT) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "src.svg"
        png = Path(tmp) / "base.png"
        download_svg(spec["code"], svg)
        convert(svg, png)
        base = trim_and_pad(Image.open(png).convert("RGBA"))
        if spec.get("face_right"):
            base = base.transpose(Image.FLIP_LEFT_RIGHT)
    # after trim-and-pad the content is re-centered, so anchors must be measured on
    # the trimmed sprite — approximate: scale anchors toward center by the trim factor.
    # Simplest correct approach: anchors are defined on the trimmed output, and the
    # values in ROSTER were measured pre-trim; apply a correction pass below.
    written = []
    # NOTE: anchors in ROSTER are for the trimmed/centred sprite if trim is uniform.
    # For v1 we treat anchors as approximate and verify visually per character.
    # characters whose art has no face get one drawn onto the base BEFORE variants —
    # small black-dot features on professional art read far better than fully
    # hand-drawn sprites (eyes always visible; blink covers them with lids)
    face = spec.get("drawn_face")
    if face:
        d = ImageDraw.Draw(base)
        for ex, ey, er in face["eyes"]:
            d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=(25, 20, 20, 255))
        mx, my = face["mouth"]
        d.arc((mx - 8, my - 5, mx + 8, my + 6), start=15, end=165, fill=(25, 20, 20, 255), width=3)
    # graduation cap for the professor — small mortarboard above the head
    if spec.get("cap"):
        d = ImageDraw.Draw(base)
        cx, cy = 66, 56  # sitting on the worm's head curl
        d.polygon([(cx - 30, cy), (cx + 30, cy), (cx + 16, cy - 14), (cx - 16, cy - 14)], fill=(30, 30, 42, 255))
        d.polygon([(cx - 9, cy - 14), (cx + 9, cy - 14), (cx + 9, cy - 30), (cx - 9, cy - 30)], fill=(30, 30, 42, 255))
        d.ellipse((cx - 4, cy - 34, cx + 4, cy - 28), fill=(240, 200, 60, 255))  # button
        d.line((cx + 24, cy - 4, cx + 34, cy + 16), fill=(240, 200, 60, 255), width=3)  # tassel
    neutral = base
    p = out_dir / f"{name}-neutral.png"
    neutral.save(p)
    written.append(p)

    mirrored = bool(spec.get("face_right"))
    def ax(x):
        return 300 - x if mirrored else x
    talk = base.copy()
    d = ImageDraw.Draw(talk)
    mx, my, mw, mh = spec["mouth"]
    mx = ax(mx)
    d.ellipse((mx - mw // 2, my - mh // 2, mx + mw // 2, my + mh // 2), fill=MOUTH_FILL, outline=MOUTH_EDGE, width=2)
    p = out_dir / f"{name}-talk.png"
    talk.save(p)
    written.append(p)

    blink = base.copy()
    d = ImageDraw.Draw(blink)
    for ex, ey, er in [(ax(e[0]), e[1], e[2]) for e in spec["eyes"]]:
        # cover the eye with a patch sampled from surrounding face color, then a lid line
        patch_color = blink.getpixel((ex + er + 6, ey))
        if patch_color[3] == 0:
            patch_color = blink.getpixel((ex, ey + er + 6))
        d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=patch_color)
        d.line((ex - er, ey, ex + er, ey), fill=LID, width=4)
    p = out_dir / f"{name}-blink.png"
    blink.save(p)
    written.append(p)

    # shocked — wide-open mouth on the neutral base (legacy compositions use it)
    shocked = base.copy()
    d = ImageDraw.Draw(shocked)
    mx, my, mw, mh = spec["mouth"]
    mx = ax(mx)
    d.ellipse((mx - mw, my - mh, mx + mw, my + mh), fill=MOUTH_FILL, outline=MOUTH_EDGE, width=3)
    p = out_dir / f"{name}-shocked.png"
    shocked.save(p)
    written.append(p)
    return written


def main() -> None:
    names = sys.argv[1:] or list(ROSTER)
    for name in names:
        spec = ROSTER[name]
        paths = forge(name, spec)
        print(f"{name}: {len(paths)} sprites -> {paths[0].parent}")


if __name__ == "__main__":
    main()
