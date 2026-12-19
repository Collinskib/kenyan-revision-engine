from __future__ import annotations

import asyncio
import hashlib
import math
import random
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ANTON = ROOT / "assets" / "fonts" / "Anton-Regular.ttf"
OSWALD = ROOT / "assets" / "fonts" / "Oswald-Bold.ttf"
W, H = 1280, 720
FPS = 20

NAVY = (9, 24, 48)
PANEL = (15, 42, 75)
GREEN = (34, 160, 91)
LIME = (94, 197, 99)
AMBER = (245, 177, 57)
RED = (207, 64, 56)
BLUE = (50, 151, 214)
SKY = (126, 197, 239)
WHITE = (250, 252, 255)
INK = (18, 27, 37)
SOIL = (116, 74, 42)
DARK_SOIL = (70, 42, 27)


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"command failed: {' '.join(cmd[:5])}\n{(exc.stderr or '')[-3000:]}") from exc


def ffmpeg_bin() -> str:
    local = ROOT / ".venv" / "bin" / "ffmpeg"
    return str(local) if local.exists() else (shutil.which("ffmpeg") or "ffmpeg")


def ffprobe_bin() -> str:
    local = ROOT / ".venv" / "bin" / "ffprobe"
    return str(local) if local.exists() else (shutil.which("ffprobe") or "ffprobe")


def audio_duration(path: Path) -> float:
    result = run([ffprobe_bin(), "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return float(result.stdout.strip())


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        test = f"{cur} {word}".strip()
        if draw.textlength(test, font=fnt) <= width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def text_center(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, fnt, fill, stroke_width=0, stroke_fill=None):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=fnt, stroke_width=stroke_width)
    draw.text((x - (box[2]-box[0])/2, y - (box[3]-box[1])/2 - box[1]/2), text, font=fnt, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)


def rounded_panel(draw, box, fill, outline=None, width=2, radius=24):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def ellipse_shadow(draw, x, y, rx, alpha=70):
    overlay = Image.new("RGBA", (int(rx*2+8), int(rx*0.45+8)), (0,0,0,0))
    od = ImageDraw.Draw(overlay)
    od.ellipse((4,4,rx*2+4,rx*0.45+4), fill=(0,0,0,alpha))
    return overlay, (int(x-rx-4), int(y-rx*0.225-4))


def draw_beka(mouth=False, blink=False, emotion="neutral") -> Image.Image:
    im = Image.new("RGBA", (300, 430), (0,0,0,0))
    d = ImageDraw.Draw(im)
    d.line((120, 360, 106, 414), fill=(54, 38, 28, 255), width=18)
    d.line((180, 360, 194, 414), fill=(54, 38, 28, 255), width=18)
    d.ellipse((86, 400, 126, 423), fill=(32,32,32,255))
    d.ellipse((174, 400, 214, 423), fill=(32,32,32,255))
    d.rounded_rectangle((86, 190, 214, 365), radius=48, fill=(29,130,82,255), outline=(12,77,48,255), width=6)
    d.polygon([(88,220),(48,284),(68,304),(105,246)], fill=(29,130,82,255), outline=(12,77,48,255))
    d.polygon([(212,220),(252,284),(232,304),(195,246)], fill=(29,130,82,255), outline=(12,77,48,255))
    d.ellipse((47,288,76,316), fill=(116,72,42,255))
    d.ellipse((224,288,253,316), fill=(116,72,42,255))
    d.rectangle((116,345,184,376), fill=(42,75,122,255))
    d.ellipse((82, 48, 218, 198), fill=(130,79,45,255), outline=(55,34,25,255), width=5)
    d.pieslice((78,34,222,150),180,360,fill=(22,20,18,255))
    d.ellipse((94,62,124,92), fill=(22,20,18,255))
    d.ellipse((176,62,206,92), fill=(22,20,18,255))
    eye_y = 121
    if blink:
        d.line((111,eye_y,137,eye_y), fill=(20,20,20,255), width=5)
        d.line((163,eye_y,189,eye_y), fill=(20,20,20,255), width=5)
    else:
        d.ellipse((110,eye_y-14,136,eye_y+14), fill=WHITE+(255,))
        d.ellipse((164,eye_y-14,190,eye_y+14), fill=WHITE+(255,))
        d.ellipse((119,eye_y-6,130,eye_y+7), fill=INK+(255,))
        d.ellipse((173,eye_y-6,184,eye_y+7), fill=INK+(255,))
    d.arc((113,139,187,180), 15, 165, fill=(67,35,24,255), width=4)
    if emotion == "shocked":
        d.ellipse((134,154,166,188), fill=(64,24,24,255), outline=(42,15,15,255), width=3)
    elif mouth:
        d.ellipse((132,153,168,180), fill=(76,24,28,255))
        d.ellipse((139,166,161,179), fill=(229,110,105,255))
    else:
        d.arc((127,143,173,180), 10, 170, fill=(54,25,21,255), width=6)
    d.line((101,111,136,104), fill=(26,20,17,255), width=5)
    d.line((164,104,199,111), fill=(26,20,17,255), width=5)
    return im


def draw_mama_soil(mouth=False, blink=False, emotion="neutral") -> Image.Image:
    im = Image.new("RGBA", (360, 350), (0,0,0,0))
    d = ImageDraw.Draw(im)
    d.pieslice((42, 84, 318, 342), 180, 360, fill=(115,72,41,255), outline=(61,38,25,255), width=6)
    d.rectangle((42, 210, 318, 330), fill=(115,72,41,255))
    d.ellipse((42,285,318,342), fill=(91,53,34,255))
    d.arc((72,180,288,319), 0,180, fill=(79,45,28,255), width=5)
    for x,y in [(104,270),(147,294),(212,279),(250,304)]:
        d.ellipse((x-8,y-5,x+8,y+5), fill=(63,37,25,110))
    for x in [83,124,166,207,248]:
        d.line((x,88,x+8,53), fill=(41,132,65,255), width=7)
        d.line((x+4,82,x+24,58), fill=(72,169,79,255), width=5)
    eye_y=177
    if blink:
        d.line((122,eye_y,150,eye_y), fill=INK+(255,), width=5)
        d.line((207,eye_y,235,eye_y), fill=INK+(255,), width=5)
    else:
        d.ellipse((119,eye_y-17,151,eye_y+15), fill=WHITE+(255,), outline=(52,35,27,255), width=3)
        d.ellipse((204,eye_y-17,236,eye_y+15), fill=WHITE+(255,), outline=(52,35,27,255), width=3)
        d.ellipse((130,eye_y-6,143,eye_y+8), fill=INK+(255,))
        d.ellipse((215,eye_y-6,228,eye_y+8), fill=INK+(255,))
    d.arc((138,205,220,250), 15,165,fill=(66,34,24,255),width=5)
    if emotion == "worried":
        d.line((112,155,148,165), fill=(45,25,19,255), width=5)
        d.line((243,155,207,165), fill=(45,25,19,255), width=5)
        d.ellipse((254,140,267,157), fill=(130,205,235,210))
    if mouth:
        d.ellipse((158,218,203,251), fill=(91,31,35,255))
        d.ellipse((168,235,194,250), fill=(232,121,108,255))
    elif emotion == "worried":
        d.arc((153,219,208,260), 190,350,fill=(58,29,24,255),width=6)
    else:
        d.arc((153,210,208,247), 10,170,fill=(58,29,24,255),width=6)
    d.line((69,218,27,254), fill=(92,55,34,255), width=15)
    d.line((291,218,333,254), fill=(92,55,34,255), width=15)
    d.ellipse((18,244,43,270), fill=(132,82,48,255))
    d.ellipse((318,244,343,270), fill=(132,82,48,255))
    for x in [137,157,177,197,217]:
        d.ellipse((x,263,x+12,275), fill=(222,186,126,255), outline=(91,61,31,255))
    return im


def draw_professor(mouth=False, blink=False, emotion="neutral") -> Image.Image:
    im = Image.new("RGBA", (390, 290), (0,0,0,0))
    d = ImageDraw.Draw(im)
    body=[(38,197),(65,163),(111,143),(169,137),(232,146),(288,171),(335,211)]
    d.line(body, fill=(226,121,133,255), width=54, joint="curve")
    d.line(body, fill=(159,68,82,255), width=4, joint="curve")
    for x,y,r in [(78,157,24),(136,140,24),(198,141,24),(257,159,24),(307,191,24)]:
        d.arc((x-r,y-r,x+r,y+r),80,260,fill=(159,68,82,160),width=4)
    d.ellipse((292,152,369,235), fill=(238,145,153,255), outline=(137,58,72,255), width=4)
    eye_y=181
    for cx in [318,348]:
        d.ellipse((cx-15,eye_y-15,cx+15,eye_y+15), outline=(26,48,68,255), width=4, fill=(245,250,255,230))
    d.line((333,eye_y,333+0,eye_y), fill=(26,48,68,255), width=4)
    if blink:
        d.line((312,eye_y,324,eye_y), fill=INK+(255,), width=3)
        d.line((342,eye_y,354,eye_y), fill=INK+(255,), width=3)
    else:
        d.ellipse((315,eye_y-4,322,eye_y+4), fill=INK+(255,))
        d.ellipse((345,eye_y-4,352,eye_y+4), fill=INK+(255,))
    if mouth:
        d.ellipse((329,206,349,224), fill=(92,28,38,255))
    else:
        d.arc((325,199,353,223), 10,170, fill=(93,38,45,255), width=4)
    d.polygon([(303,154),(323,98),(350,151)], fill=(28,45,72,255), outline=(13,25,42,255))
    d.rectangle((286,144,366,158), fill=(28,45,72,255))
    d.line((356,151,376,174), fill=(245,177,57,255), width=5)
    d.ellipse((372,170,382,181), fill=(245,177,57,255))
    d.line((176,181,148,232), fill=(226,121,133,255), width=13)
    d.line((148,232,105,220), fill=(226,121,133,255), width=10)
    d.rectangle((76,184,117,224), fill=(242,225,168,255), outline=(91,67,32,255), width=3)
    d.line((84,197,108,197), fill=(91,67,32,180), width=2)
    d.line((84,207,108,207), fill=(91,67,32,180), width=2)
    return im


def draw_kuku(mouth=False, blink=False, emotion="neutral") -> Image.Image:
    im = Image.new("RGBA", (280, 300), (0,0,0,0))
    d = ImageDraw.Draw(im)
    d.ellipse((42,104,202,260), fill=(246,239,209,255), outline=(117,90,52,255), width=5)
    d.polygon([(61,138),(15,106),(39,167)], fill=(225,211,170,255), outline=(117,90,52,255))
    d.ellipse((135,52,229,156), fill=(250,244,220,255), outline=(117,90,52,255), width=5)
    d.polygon([(222,98),(266,116),(220,134)], fill=(239,153,45,255), outline=(142,82,24,255))
    if mouth:
        d.polygon([(220,126),(258,151),(214,151)], fill=(174,77,35,255))
    d.ellipse((172,38,190,65), fill=(213,48,48,255))
    d.ellipse((188,29,207,64), fill=(213,48,48,255))
    d.ellipse((203,42,220,69), fill=(213,48,48,255))
    eye=(190,98)
    if emotion == "shocked":
        d.ellipse((eye[0]-18,eye[1]-18,eye[0]+18,eye[1]+18), fill=WHITE+(255,), outline=(117,90,52,255), width=3)
        d.ellipse((eye[0]-5,eye[1]-6,eye[0]+7,eye[1]+7), fill=INK+(255,))
        d.ellipse((222,128,250,154), fill=(127,48,34,255), outline=(93,35,27,255), width=2)
    elif blink:
        d.line((eye[0]-10,eye[1],eye[0]+10,eye[1]),fill=INK+(255,),width=4)
    else:
        d.ellipse((eye[0]-13,eye[1]-13,eye[0]+13,eye[1]+13), fill=WHITE+(255,))
        d.ellipse((eye[0]-4,eye[1]-5,eye[0]+5,eye[1]+6), fill=INK+(255,))
    d.ellipse((102,132,169,225), fill=(234,219,177,255), outline=(117,90,52,190), width=3)
    d.line((104,255,91,289), fill=(220,132,42,255), width=7)
    d.line((153,255,166,289), fill=(220,132,42,255), width=7)
    d.line((78,289,111,289), fill=(220,132,42,255), width=6)
    d.line((153,289,186,289), fill=(220,132,42,255), width=6)
    return im


CHARACTER_DRAWERS = {
    "beka": draw_beka,
    "mama_soil": draw_mama_soil,
    "professor_worm": draw_professor,
    "kuku": draw_kuku,
}

CHARACTER_META = {
    "beka": {"label":"BEKA", "pos":(230,610), "scale":0.92, "bubble":(80,198,455,308)},
    "mama_soil": {"label":"MAMA SOIL", "pos":(598,625), "scale":0.94, "bubble":(445,198,850,308)},
    "professor_worm": {"label":"PROFESSOR WORM", "pos":(930,610), "scale":0.82, "bubble":(730,198,1155,308)},
    "kuku": {"label":"KUKU", "pos":(1125,650), "scale":0.65, "bubble":(820,205,1195,315)},
}


@dataclass
class Beat:
    id: str
    speaker: str
    text: str
    visual: str = "farm"
    emotion: str = "neutral"
    pause_after: float = 0.22


SOIL_EROSION_BEATS = [
    Beat("missing","beka","Eh! Yesterday this farm was wearing a smart brown coat of topsoil. Today? Half of it has escaped!","farm","shocked"),
    Beat("denial","kuku","Before anybody accuses me, I only steal worms. I do not steal soil. It tastes terrible.","farm"),
    Beat("mamaAppears","mama_soil","Nobody stole me, Beka. The heavy rain carried me downhill, piece by piece!","rain"),
    Beat("wait","beka","Wait. Soil can escape?","rain","shocked"),
    Beat("definition","professor_worm","Indeed! Soil erosion is the removal and transportation of topsoil by agents such as water and wind.","definition"),
    Beat("matatu","kuku","Transportation? So the soil boarded a matatu without paying fare?","definition"),
    Beat("runoff","professor_worm","Exactly, except the matatu is runoff: rainwater flowing over bare ground.","runoff"),
    Beat("detach","mama_soil","When rain hits bare soil, it loosens my particles. Then moving water carries away the fertile top layer.","runoff"),
    Beat("nutrients","beka","That is dangerous. Topsoil is the layer rich in nutrients that crops need.","runoff"),
    Beat("windIntro","professor_worm","Correct. And water is not the only culprit. Wind can carry dry, loose soil away too.","wind"),
    Beat("dust","kuku","Ah! That explains why dust slapped my face last Tuesday!","wind"),
    Beat("types","professor_worm","Look closely. Sheet erosion removes a thin layer, rill erosion cuts small channels, and gully erosion digs large deep channels.","types"),
    Beat("smallToBig","beka","So small rills can grow into giant gullies if nobody acts?","types","shocked"),
    Beat("effects","mama_soil","Yes. Erosion reduces fertility, exposes roots, and dumps sediment into rivers and dams.","effects"),
    Beat("career","kuku","This is serious. My comedy career cannot survive on an empty farm.","effects"),
    Beat("control","professor_worm","Operation Save the Soil! Keep vegetation cover, mulch bare ground, plant grass strips, use contour farming, and terrace steep slopes.","control"),
    Beat("slowWater","beka","So we protect topsoil by covering the land and slowing down water.","control"),
    Beat("coverMe","mama_soil","Exactly. Cover me, protect me, and I will feed your crops.","control"),
    Beat("caseClosed","kuku","Case closed! The real criminal was unmanaged runoff. Somebody handcuff that raindrop!","control"),
    Beat("recap","professor_worm","Remember: erosion is removal plus transportation. Control it before small rills become giant gullies.","recap"),
]

ALLOWED_VISUALS={"farm","rain","definition","runoff","wind","types","effects","control","recap"}


def validate_beats(beats:list[Beat]) -> list[str]:
    errors=[]
    if not 10<=len(beats)<=30:
        errors.append(f"expected 10-30 beats, got {len(beats)}")
    seen=set()
    for i,beat in enumerate(beats,1):
        if beat.id in seen: errors.append(f"duplicate beat id {beat.id}")
        seen.add(beat.id)
        if beat.speaker not in CHARACTER_VOICES: errors.append(f"beat {i} unknown speaker {beat.speaker}")
        if beat.visual not in ALLOWED_VISUALS: errors.append(f"beat {i} unknown visual {beat.visual}")
        if not 4<=len(beat.text.split())<=42: errors.append(f"beat {i} text length outside 4-42 words")
    speakers={b.speaker for b in beats}
    if len(speakers)<3: errors.append("episode uses fewer than three speakers")
    return errors


SOIL_REQUIRED_TERMS=[
    "removal","transportation","topsoil","runoff","wind",
    "sheet","rill","gully","mulch","contour","terrace",
]


def soil_term_present(corpus:str,term:str) -> bool:
    import re
    patterns={
        "runoff":r"\brun-?off\b",
        "wind":r"\bwinds?\b",
        "sheet":r"\bsheets?\b",
        "rill":r"\brills?\b",
        "gully":r"\bgull(?:y|ies)\b",
        "mulch":r"\bmulch(?:es|ing)?\b",
        "contour":r"\bcontour(?:ing)?\b",
        "terrace":r"\bterrac(?:e|es|ing)\b",
    }
    return re.search(patterns.get(term,r"\b"+re.escape(term)+r"\b"),corpus) is not None


def validate_soil_curriculum(beats:list[Beat]) -> list[str]:
    errors=[]
    corpus=" ".join(b.text.lower() for b in beats)
    for term in SOIL_REQUIRED_TERMS:
        if not soil_term_present(corpus,term):
            errors.append(f"missing soil curriculum term {term}")
    counts={name:0 for name in CHARACTER_VOICES}
    positions={}
    for i,beat in enumerate(beats,1):
        counts[beat.speaker]=counts.get(beat.speaker,0)+1
        positions.setdefault(beat.visual,i)
    for speaker in CHARACTER_VOICES:
        if counts.get(speaker,0)<2:
            errors.append(f"{speaker} speaks fewer than twice")
    order=["definition","runoff","wind","types","effects","control","recap"]
    visual_positions=[positions.get(v,999) for v in order]
    if visual_positions != sorted(visual_positions):
        errors.append("soil learning arc visuals are out of order")
    return errors


def load_episode(path:Path) -> list[Beat]:
    import json
    data=json.loads(path.read_text(encoding="utf-8"))
    rows=data.get("beats") if isinstance(data,dict) else data
    if not isinstance(rows,list):
        raise ValueError("episode JSON must contain a beats array")
    beats=[]
    for i,row in enumerate(rows,1):
        beats.append(Beat(
            id=str(row.get("id") or f"beat{i:02d}"),
            speaker=str(row["speaker"]),
            text=str(row["text"]).strip(),
            visual=str(row.get("visual","farm")),
            emotion=str(row.get("emotion","neutral")),
        ))
    errors=validate_beats(beats)
    if errors:
        raise ValueError("invalid episode JSON: "+"; ".join(errors))
    return beats


CHARACTER_VOICES = {
    "beka": {"voice":"en-KE-ChilembaNeural", "pitch":"+7Hz", "rate":"+14%"},
    "mama_soil": {"voice":"en-KE-AsiliaNeural", "pitch":"+0Hz", "rate":"+11%"},
    "professor_worm": {"voice":"en-TZ-ElimuNeural", "pitch":"-4Hz", "rate":"+13%"},
    "kuku": {"voice":"en-NG-EzinneNeural", "pitch":"+10Hz", "rate":"+16%"},
    "turtle": {"voice":"en-NG-AbeoNeural", "pitch":"-2Hz", "rate":"+5%"},
    "lion": {"voice":"en-KE-AsiliaNeural", "pitch":"-6Hz", "rate":"+6%"},
    "goat": {"voice":"en-KE-ChilembaNeural", "pitch":"+14Hz", "rate":"+15%"},
    "rabbit": {"voice":"en-TZ-DaudiNeural", "pitch":"+8Hz", "rate":"+16%"},
    "owl": {"voice":"en-TZ-ElimuNeural", "pitch":"-8Hz", "rate":"+4%"},
    "chick": {"voice":"en-NG-EzinneNeural", "pitch":"+16Hz", "rate":"+18%"},
}


async def synthesize_line(text: str, voice: str, rate: str, pitch: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    await edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch).save(str(target))


async def synthesize_all(beats: list[Beat], out_dir: Path) -> list[Path]:
    paths=[]
    jobs=[]
    sem=asyncio.Semaphore(3)
    async def one(i, beat):
        cfg=CHARACTER_VOICES[beat.speaker]
        target=out_dir / f"{i:02d}-{beat.id}-{beat.speaker}.mp3"
        key=hashlib.sha256(f"{beat.text}|{cfg['voice']}|{cfg['rate']}|{cfg['pitch']}".encode()).hexdigest()
        marker=target.with_suffix(target.suffix+".hash")
        if target.exists() and marker.exists() and marker.read_text().strip()==key and target.stat().st_size>1000:
            paths.append((i,target))
            return
        async with sem:
            last=None
            for attempt in range(4):
                try:
                    await asyncio.wait_for(synthesize_line(beat.text,cfg["voice"],cfg["rate"],cfg["pitch"],target),timeout=45)
                    if not target.exists() or target.stat().st_size<=1000:
                        raise RuntimeError("TTS produced an empty clip")
                    marker.write_text(key)
                    paths.append((i,target))
                    return
                except asyncio.TimeoutError as exc:
                    last=exc
                    if target.exists() and target.stat().st_size>1000:
                        marker.write_text(key)
                        paths.append((i,target))
                        return
                except Exception as exc:
                    last=exc
                if target.exists() and target.stat().st_size==0:
                    target.unlink()
                await asyncio.sleep(1+attempt)
            raise RuntimeError(f"TTS failed for {beat.id}: {last}")
    for i,beat in enumerate(beats,1):
        jobs.append(asyncio.create_task(one(i,beat)))
    await asyncio.gather(*jobs)
    return [p for _,p in sorted(paths)]


def trim_dialogue_audio(audio_paths: list[Path], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    trimmed=[]
    filter_chain=(
        "aresample=48000,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,"
        "areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,"
        "areverse"
    )
    for source in audio_paths:
        target=out_dir/(source.stem+".wav")
        key=hashlib.sha256((str(source.resolve())+str(source.stat().st_mtime_ns)+filter_chain).encode()).hexdigest()
        marker=target.with_suffix(target.suffix+".hash")
        if target.exists() and marker.exists() and marker.read_text().strip()==key and target.stat().st_size>2000:
            trimmed.append(target)
            continue
        run([ffmpeg_bin(),"-y","-nostats","-loglevel","error","-i",str(source),"-af",filter_chain,"-c:a","pcm_s16le",str(target)])
        marker.write_text(key)
        trimmed.append(target)
    return trimmed


def build_timeline(beats: list[Beat], audio_paths: list[Path], intro=1.8) -> list[dict]:
    rows=[]
    cursor=intro
    for beat,path in zip(beats,audio_paths):
        dur=audio_duration(path)
        rows.append({"beat":beat,"audio":path,"start":cursor,"end":cursor+dur,"duration":dur})
        cursor += dur + beat.pause_after
    return rows


def active_beat(timeline: list[dict], t: float) -> tuple[dict|None,float]:
    for row in timeline:
        if row["start"] <= t <= row["end"]:
            return row,(t-row["start"])/max(row["duration"],0.001)
    return None,0.0


def visible_characters(timeline: list[dict], t: float) -> set[str]:
    seen={"beka","kuku"}
    for row in timeline:
        if row["start"] <= t:
            seen.add(row["beat"].speaker)
    return seen


def draw_background() -> Image.Image:
    im=Image.new("RGB",(W,H),SKY)
    d=ImageDraw.Draw(im)
    for y in range(0,430):
        blend=y/430
        col=tuple(int(SKY[i]*(1-blend)+(205,233,248)[i]*blend) for i in range(3))
        d.line((0,y,W,y),fill=col)
    d.ellipse((1040,48,1148,156),fill=(255,218,95),outline=(245,177,57),width=5)
    for cx,cy,s in [(145,108,1.0),(355,75,0.72),(890,128,0.9)]:
        fill=(255,255,255,235)
        d.ellipse((cx-70*s,cy-22*s,cx+20*s,cy+28*s),fill=fill)
        d.ellipse((cx-20*s,cy-42*s,cx+72*s,cy+30*s),fill=fill)
        d.ellipse((cx+40*s,cy-18*s,cx+115*s,cy+32*s),fill=fill)
    d.polygon([(0,360),(260,315),(520,348),(790,300),(1280,355),(1280,720),(0,720)],fill=(78,151,78))
    d.polygon([(0,440),(300,385),(650,425),(965,370),(1280,420),(1280,720),(0,720)],fill=(101,166,77))
    d.polygon([(0,535),(360,470),(810,515),(1280,485),(1280,720),(0,720)],fill=(126,92,53))
    for i in range(13):
        x0=-100+i*125
        d.line((x0,720,x0+420,493),fill=(76,126,55,255),width=9)
        d.line((x0+14,720,x0+434,496),fill=(142,102,61,255),width=3)
    for x in range(90,1190,115):
        y=520+(x%3)*13
        d.line((x,y,x+13,y-48),fill=(36,121,54),width=5)
        d.line((x+4,y-20,x-18,y-38),fill=(50,148,65),width=4)
        d.line((x+8,y-20,x+30,y-42),fill=(50,148,65),width=4)
    river=[(1045,720),(1105,657),(1160,608),(1210,559),(1280,520),(1280,720)]
    d.polygon(river,fill=(62,157,207))
    d.line((1105,657,1160,608,1210,559),fill=(169,224,244),width=5)
    return im


BACKGROUND_CACHE: Image.Image|None=None
SPRITE_CACHE: dict[tuple,Image.Image]={}


def background() -> Image.Image:
    global BACKGROUND_CACHE
    if BACKGROUND_CACHE is None:
        BACKGROUND_CACHE=draw_background().convert("RGBA")
    return BACKGROUND_CACHE.copy()


def sprite(name: str, mouth: bool, blink: bool, emotion: str) -> Image.Image:
    key=(name,mouth,blink,emotion)
    if key not in SPRITE_CACHE:
        SPRITE_CACHE[key]=CHARACTER_DRAWERS[name](mouth,blink,emotion)
    return SPRITE_CACHE[key]


def paste_scaled(base: Image.Image, spr: Image.Image, pos: tuple[float,float], scale: float, opacity: float=1.0):
    sw=max(1,int(spr.width*scale)); sh=max(1,int(spr.height*scale))
    layer=spr.resize((sw,sh),Image.Resampling.LANCZOS)
    if opacity<1:
        alpha=layer.getchannel("A").point(lambda p:int(p*opacity))
        layer.putalpha(alpha)
    base.alpha_composite(layer,(int(pos[0]-sw/2),int(pos[1]-sh)))


def draw_rain_overlay(d: ImageDraw.ImageDraw,t:float,intensity=1.0):
    rnd=random.Random(42)
    for i in range(70):
        x=(rnd.random()*W + t*120*(0.6+rnd.random()))%W
        y=(rnd.random()*H + t*530*(0.7+rnd.random()*0.6))%H
        length=24+rnd.random()*25
        d.line((x,y,x-10,y+length),fill=(205,235,255,150),width=2)
    for i in range(16):
        x=(i*83+t*95)%W
        y=500+math.sin(i*1.7+t*2)*20
        d.ellipse((x,y,x+9,y+5),fill=(92,56,34,190))
        d.line((x-25,y+3,x,y+3),fill=(109,70,39,100),width=2)


def draw_wind_overlay(d,t):
    for k in range(6):
        y=170+k*68+math.sin(t*2+k)*12
        xoff=(t*180+k*130)%420
        for x0 in range(-450,1300,420):
            x=x0+xoff
            pts=[]
            for j in range(36):
                xx=x+j*11
                pts.append((xx,y+math.sin(j/5)*13))
            d.line(pts,fill=(235,225,184,150),width=4)
        for i in range(9):
            x=(i*151+t*240+k*47)%W
            yy=y+20+math.sin(i)*16
            d.ellipse((x,yy,x+7,yy+4),fill=(174,130,74,130))


def draw_teaching_card(d, visual: str, t: float):
    if visual in {"definition","runoff"}:
        rounded_panel(d,(760,34,1238,165),fill=(9,35,58,232),outline=(87,190,132,255),width=3,radius=24)
        title=font(ANTON,34); small=font(OSWALD,23)
        d.text((785,54),"SOIL EROSION",font=title,fill=(245,213,95))
        d.text((785,101),"REMOVAL  +  TRANSPORTATION",font=small,fill=WHITE)
        d.text((785,132),"of fertile topsoil",font=small,fill=(161,220,185))
    elif visual=="types":
        rounded_panel(d,(92,34,1188,196),fill=(9,35,58,238),outline=(245,177,57,255),width=3,radius=26)
        titlef=font(ANTON,31); labf=font(OSWALD,22); tiny=font(OSWALD,18)
        panels=[(120,"SHEET","thin even layer",(112,140)),(480,"RILL","small channels",(450,140)),(840,"GULLY","deep channels",(810,140))]
        d.text((120,48),"TYPES OF WATER EROSION",font=titlef,fill=(245,213,95))
        for x,label,desc,(dx,dy) in panels:
            d.rounded_rectangle((x,92,x+330,180),radius=18,fill=(236,199,129,255),outline=(73,50,31,255),width=3)
            if label=="SHEET":
                d.rectangle((x+28,132,x+302,155),fill=(126,78,42,255)); d.rectangle((x+28,124,x+302,132),fill=(92,55,34,255))
            elif label=="RILL":
                for xx in [x+75,x+155,x+235]: d.line((xx,112,xx+12,166),fill=(92,55,34,255),width=10)
            else:
                d.polygon([(x+150,104),(x+104,172),(x+210,172)],fill=(82,45,28,255))
            d.text((x+18,100),label,font=labf,fill=(58,35,22))
            d.text((x+18,154),desc,font=tiny,fill=(94,61,38))
    elif visual=="effects":
        rounded_panel(d,(765,34,1238,169),fill=(79,27,30,235),outline=(245,177,57,255),width=3,radius=24)
        hf=font(ANTON,30); sf=font(OSWALD,21)
        d.text((790,51),"WHAT EROSION DAMAGES",font=hf,fill=(255,211,91))
        for j,txt in enumerate(["soil fertility","plant roots","rivers + dams"]):
            d.text((790+j*145,103),"• "+txt,font=sf,fill=WHITE)
    elif visual in {"control","recap"}:
        rounded_panel(d,(74,32,1208,180),fill=(13,70,52,238),outline=(117,216,134,255),width=3,radius=26)
        hf=font(ANTON,29); sf=font(OSWALD,20)
        d.text((100,47),"OPERATION SAVE THE SOIL",font=hf,fill=(245,213,95))
        methods=[("COVER"," vegetation"),("MULCH","bare ground"),("GRASS","strips"),("CONTOUR","farming"),("TERRACE","slopes")]
        for i,(a,b) in enumerate(methods):
            x=105+i*216
            d.ellipse((x,91,x+50,141),fill=(78,166,82,255),outline=(213,241,177,255),width=3)
            if i==0:
                d.line((x+25,130,x+25,102),fill=WHITE,width=4); d.line((x+25,112,x+10,103),fill=WHITE,width=3); d.line((x+25,112,x+40,103),fill=WHITE,width=3)
            elif i==1:
                for q in range(4): d.line((x+9+q*9,128,x+21+q*9,106),fill=WHITE,width=3)
            elif i==2:
                for q in range(3): d.line((x+11+q*12,132,x+18+q*12,101),fill=WHITE,width=4)
            elif i==3:
                d.arc((x+7,102,x+45,143),190,350,fill=WHITE,width=4); d.arc((x+15,110,x+39,137),190,350,fill=WHITE,width=3)
            else:
                for q in range(3): d.line((x+8,128-q*10,x+43,128-q*10),fill=WHITE,width=3)
            d.text((x+58,94),a,font=sf,fill=(245,213,95))
            d.text((x+58,120),b,font=sf,fill=WHITE)


def draw_rain_matatu(d,t):
    x=460+math.sin(t*2)*8
    y=238
    d.rounded_rectangle((x,y,x+230,y+72),radius=16,fill=(43,119,182,235),outline=(17,63,104,255),width=4)
    d.rectangle((x+28,y+14,x+82,y+45),fill=(179,224,246,255))
    d.rectangle((x+99,y+14,x+153,y+45),fill=(179,224,246,255))
    d.text((x+65,y+49),"RUNOFF",font=font(OSWALD,18),fill=WHITE)
    d.ellipse((x+28,y+55,x+68,y+95),fill=(25,36,45,255)); d.ellipse((x+158,y+55,x+198,y+95),fill=(25,36,45,255))
    for i in range(4):
        d.ellipse((x+55+i*33,y+26,x+68+i*33,y+39),fill=(107,67,40,255))


def speech_bubble(d, speaker: str, text: str, progress: float):
    meta=CHARACTER_META[speaker]
    box=meta["bubble"]
    rounded_panel(d,box,fill=(255,255,255,238),outline=(29,48,68,255),width=4,radius=24)
    x0,y0,x1,y1=box
    cx=(x0+x1)//2
    tail_y=y1
    target=meta["pos"]
    d.polygon([(cx-18,tail_y-2),(cx+18,tail_y-2),(target[0],target[1]-165)],fill=(255,255,255,238),outline=(29,48,68,255))
    namef=font(ANTON,20); bodyf=font(OSWALD,23)
    d.text((x0+20,y0+9),meta["label"],font=namef,fill=(25,103,73))
    match=re.search(r"[^.!?]+[.!?]", text)
    first_sentence=(match.group(0) if match else text).strip()
    shown=first_sentence[:76]
    if len(first_sentence)>76 or len(text)>len(first_sentence)+2:
        shown=shown.rstrip(" .,!") + "…"
    lines=wrap(d,shown,bodyf,x1-x0-42)[:2]
    yy=y0+42
    for line in lines:
        d.text((x0+20,yy),line,font=bodyf,fill=INK)
        yy+=29


def draw_caption_bar(d,text:str,speaker:str):
    overlay=Image.new("RGBA",(W,116),(0,0,0,0))
    od=ImageDraw.Draw(overlay)
    od.rounded_rectangle((70,4,1210,112),radius=24,fill=(5,16,30,218))
    capf=font(OSWALD,29); namef=font(ANTON,20)
    color={"beka":(92,207,133),"mama_soil":(218,160,94),"professor_worm":(239,125,148),"kuku":(247,211,91)}[speaker]
    label=CHARACTER_META[speaker]["label"]
    chip_w=int(od.textlength(label,font=namef)+32)
    od.rounded_rectangle((92,18,92+chip_w,52),radius=14,fill=color+(255,))
    text_center(od,(92+chip_w/2,35),label,namef,(10,30,42))
    lines=wrap(od,text,capf,840)
    yy=66 if len(lines)==1 else 49
    for line in lines[:2]:
        text_center(od,(730,yy),line,capf,WHITE)
        yy+=34
    return overlay


def compose_frame(timeline: list[dict], t: float, total: float) -> Image.Image:
    row,progress=active_beat(timeline,t)
    visual=row["beat"].visual if row else "farm"
    im=background()
    d=ImageDraw.Draw(im,"RGBA")
    if visual in {"rain","runoff","definition"}:
        draw_rain_overlay(d,t,0.8 if visual=="definition" else 1.0)
    if visual=="wind":
        draw_wind_overlay(d,t)
    if visual=="runoff":
        draw_rain_matatu(d,t)
    if visual=="recap":
        draw_wind_overlay(d,t*0.4)
    seen=visible_characters(timeline,t)
    order=["mama_soil","beka","professor_worm","kuku"]
    for name in order:
        if name not in seen: continue
        meta=CHARACTER_META[name]
        active=row is not None and row["beat"].speaker==name
        entrance_rows=[r for r in timeline if r["beat"].speaker==name]
        entrance_start=entrance_rows[0]["start"] if entrance_rows else 0
        enter=smoothstep((t-entrance_start+0.15)/0.7) if name not in {"beka","kuku"} else 1.0
        phase=hash(name)%10
        bob=math.sin(t*(5.5 if active else 1.6)+phase)*(5 if active else 2)
        mouth=False
        if active:
            mouth=(math.sin(t*23+phase)+math.sin(t*11.7))> -0.25
        blink=(t*0.41+phase)%3.7<0.09
        emotion=row["beat"].emotion if active and row else "neutral"
        scale=meta["scale"]*(1.045 if active else 0.96)*(0.45+0.55*enter)
        opacity=(1.0 if active else 0.82)*enter
        x,y=meta["pos"]
        if name=="kuku":
            x+=math.sin(t*2.1)*7
            y+=abs(math.sin(t*5.5))*(-4 if active else 0)
        shadow,pos=ellipse_shadow(d,x,y+5,95*scale,55)
        im.alpha_composite(shadow,pos)
        paste_scaled(im,sprite(name,mouth,blink,emotion),(x,y+bob-(1-enter)*90),scale,opacity)
    if visual in {"definition","runoff","types","effects","control","recap"}:
        draw_teaching_card(d,visual,t)
    if row:
        speech_bubble(d,row["beat"].speaker,row["beat"].text,progress)
        caption=draw_caption_bar(ImageDraw.Draw(im),row["beat"].text,row["beat"].speaker)
        im.alpha_composite(caption,(0,H-116))
    d=ImageDraw.Draw(im,"RGBA")
    if visual not in {"definition","runoff","types","effects","control","recap"}:
        d.rounded_rectangle((24,20,244,63),radius=18,fill=(8,28,48,225))
        d.text((44,29),"SOIL DETECTIVES",font=font(ANTON,22),fill=(245,213,95))
    if t<1.8:
        alpha=int(230*min(1,(1.8-t)/0.7) if t>1.1 else 230)
        d.rounded_rectangle((260,238,1020,390),radius=30,fill=(5,20,38,alpha))
        text_center(d,(640,293),"THE GREAT SOIL ESCAPE",font(ANTON,64),(255,223,92,alpha),3,(8,20,30,alpha))
        text_center(d,(640,348),"a funny soil erosion revision play",font(OSWALD,28),(255,255,255,alpha))
    zoom=1.0+0.018*math.sin(t*0.21)+0.018*smoothstep(t/max(total,1))
    zw,zh=int(W*zoom),int(H*zoom)
    im=im.resize((zw,zh),Image.Resampling.BICUBIC)
    left=(zw-W)//2; top=(zh-H)//2
    return im.crop((left,top,left+W,top+H)).convert("RGB")


def srt_time(seconds:float)->str:
    ms=int(round(seconds*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def write_srt(timeline:list[dict],path:Path):
    cues=[]
    for i,row in enumerate(timeline,1):
        cues.append(f"{i}\n{srt_time(row['start'])} --> {srt_time(row['end'])}\n{row['beat'].speaker.replace('_',' ').title()}: {row['beat'].text}\n")
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("\n".join(cues),encoding="utf-8")


def render_video_frames(timeline:list[dict],out_path:Path,total:float,fps:int=FPS,width:int=W,height:int=H):
    out_path.parent.mkdir(parents=True,exist_ok=True)
    cmd=[ffmpeg_bin(),"-y","-nostats","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r",str(fps),"-i","-",
         "-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(out_path)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    frames=int(math.ceil(total*fps))
    try:
        for n in range(frames):
            frame=compose_frame(timeline,n/fps,total)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        err=proc.stderr.read().decode(errors="replace") if proc.stderr else ""
        code=proc.wait()
        if code!=0:
            raise RuntimeError("ffmpeg frame encode failed:\n"+err[-3000:])
    finally:
        if proc.poll() is None:
            proc.kill()


def mix_audio(timeline:list[dict],out_path:Path,total:float):
    inputs=[]
    for row in timeline: inputs += ["-i",str(row["audio"])]
    filter_parts=[]
    labels=[]
    for i,row in enumerate(timeline):
        delay=int(round(row["start"]*1000))
        filter_parts.append(f"[{i}:a]aresample=48000,adelay={delay}:all=1,volume=1.0[a{i}]")
        labels.append(f"[a{i}]")
    n=len(timeline)
    bed_index=n
    inputs += ["-f","lavfi","-i",f"anoisesrc=color=pink:amplitude=0.028:duration={total:.3f}"]
    filter_parts.append(f"[{bed_index}:a]lowpass=f=850,volume=0.18,afade=t=in:st=0:d=1.2,afade=t=out:st={max(0,total-2):.2f}:d=2[bed]")
    labels.append("[bed]")
    sfx_specs=[]
    previous_visual=None
    for row in timeline:
        visual=row["beat"].visual
        if visual != previous_visual and visual in {"types","control","recap","effects"}:
            sfx_specs.append((row["start"]+0.08,760 if visual!="effects" else 420,0.16,0.08))
        previous_visual=visual
    for j,(start,hz,dur,vol) in enumerate(sfx_specs):
        idx=n+1+j
        inputs += ["-f","lavfi","-i",f"sine=frequency={hz}:duration={dur}"]
        delay=int(round(start*1000))
        filter_parts.append(f"[{idx}:a]volume={vol},adelay={delay}:all=1[s{j}]")
        labels.append(f"[s{j}]")
    mix="".join(labels)+f"amix=inputs={len(labels)}:normalize=0,loudnorm=I=-16:TP=-1.2:LRA=10,aresample=48000[aout]"
    filter_complex=";".join(filter_parts+[mix])
    out_path.parent.mkdir(parents=True,exist_ok=True)
    run([ffmpeg_bin(),"-y",*inputs,"-filter_complex",filter_complex,"-map","[aout]","-c:a","aac","-b:a","160k","-t",f"{total:.3f}",str(out_path)])


def mux(video_path:Path,audio_path:Path,out_path:Path):
    run([ffmpeg_bin(),"-y","-i",str(video_path),"-i",str(audio_path),"-map","0:v","-map","1:a","-c:v","copy","-c:a","copy","-movflags","+faststart",str(out_path)])


def write_manifest(timeline:list[dict],out_dir:Path,video:Path,audio:Path,final:Path):
    import json
    payload={
        "format":"character-play-v1",
        "topic":"soil erosion",
        "fps":FPS,
        "resolution":[W,H],
        "duration":max(r["end"] for r in timeline)+0.5,
        "characters":sorted(CHARACTER_META),
        "voices":CHARACTER_VOICES,
        "beats":[{"id":r["beat"].id,"speaker":r["beat"].speaker,"start":round(r["start"],3),"end":round(r["end"],3),"visual":r["beat"].visual,"text":r["beat"].text} for r in timeline],
        "files":{"silent_video":str(video),"mixed_audio":str(audio),"final_video":str(final)},
        "chatgpt_recommendation_source":"data/chatgpt-kaggle-character-video-recommendations.txt",
    }
    (out_dir/"production-manifest.json").write_text(__import__("json").dumps(payload,indent=2),encoding="utf-8")
    return payload


def write_thumbnail(timeline:list[dict],out_path:Path):
    frame=compose_frame(timeline,0.7,max(r["end"] for r in timeline)+0.55).convert("RGBA")
    d=ImageDraw.Draw(frame,"RGBA")
    d.rounded_rectangle((52,594,650,686),radius=24,fill=(7,24,43,232),outline=(245,177,57,255),width=4)
    d.text((82,614),"SOIL EROSION",font=font(ANTON,50),fill=(255,219,83))
    d.text((84,666),"causes • types • control",font=font(OSWALD,24),fill=WHITE)
    out_path.parent.mkdir(parents=True,exist_ok=True)
    frame.convert("RGB").save(out_path,quality=94)


def write_upload_metadata(out_dir:Path,final:Path,thumbnail:Path,duration:float):
    import json
    description=(
        "A funny character-driven revision mini-play about soil erosion for Kenyan learners.\n\n"
        "In this episode, Beka, Mama Soil, Professor Worm and Kuku investigate disappearing topsoil, "
        "water and wind erosion, sheet/rill/gully erosion, erosion effects, and practical control methods.\n\n"
        "Learning points: removal and transportation of topsoil; runoff; wind erosion; soil fertility; vegetation cover; mulching; grass strips; contour farming; terracing.\n\n"
        "Generated as a private review copy by the revision-youtube-ai character-play pipeline. Educational accuracy and pacing require human review before publication."
    )
    payload={
        "title":"The Great Soil Escape | Funny Soil Erosion Revision Play",
        "description":description,
        "tags":["soil erosion","kenyan revision","cbc revision","agriculture revision","educational cartoon","soil conservation","grade 7"],
        "category_id":"27",
        "privacy":"private",
        "thumbnail_path":str(thumbnail),
        "duration_seconds":round(duration,3),
        "made_for_kids_configurable":False,
        "human_review_required":True,
        "source_video":str(final),
    }
    (out_dir/"upload-metadata.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
    return payload


def produce_character_play(beats:list[Beat],out_dir:Path,force_tts:bool=False) -> dict:
    errors=validate_beats(beats)
    if errors:
        raise ValueError("invalid character-play beats: "+"; ".join(errors))
    out_dir.mkdir(parents=True,exist_ok=True)
    audio_dir=out_dir/"dialogue"
    if force_tts and audio_dir.exists():
        for p in audio_dir.glob("*"):
            p.unlink()
    audio_paths=asyncio.run(synthesize_all(beats,audio_dir))
    dialogue_paths=trim_dialogue_audio(audio_paths,out_dir/"dialogue-trimmed")
    timeline=build_timeline(beats,dialogue_paths)
    total=max(r["end"] for r in timeline)+0.55
    write_srt(timeline,out_dir/"soil-erosion-play.srt")
    silent=out_dir/"soil-erosion-play-video-only.mp4"
    mixed=out_dir/"soil-erosion-play-mix.m4a"
    final=out_dir/"soil-erosion-revision-play-sample.mp4"
    render_video_frames(timeline,silent,total)
    mix_audio(timeline,mixed,total)
    mux(silent,mixed,final)
    manifest=write_manifest(timeline,out_dir,silent,mixed,final)
    thumbnail=out_dir/"soil-erosion-thumbnail.png"
    write_thumbnail(timeline,thumbnail)
    metadata=write_upload_metadata(out_dir,final,thumbnail,total)
    return {"final":str(final),"duration":total,"manifest":manifest,"metadata":metadata,"thumbnail":str(thumbnail),"srt":str(out_dir/"soil-erosion-play.srt")}


def produce_soil_sample(out_dir:Path,force_tts:bool=False) -> dict:
    return produce_character_play(SOIL_EROSION_BEATS,out_dir,force_tts=force_tts)
