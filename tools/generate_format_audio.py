#!/usr/bin/env python3
"""Generate narration audio for a creative-engine scene script and emit a typed
timing module for the Remotion FormatVideo composition.

Implements the narration-sync rule: measure ACTUAL audio durations, then derive
scene start/end frames — never guess from word counts.

Usage:
  python3 tools/generate_format_audio.py data/percentages-production/scenes-script.json
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import edge_tts  # noqa: E402

from revision_engine.cartoonplay import CHARACTER_VOICES, audio_duration, ffmpeg_bin  # noqa: E402

FPS = 30
GAP_AFTER_LINE = 0.45       # natural pause between speakers
GAP_BEFORE_SCENE = 0.9      # breathing room at scene boundaries
INTRO_PAD = 1.2             # silence before first line
COUNTDOWN_EXTRA_TAIL = 1.0  # pause after countdown completes before next scene


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


async def synthesize_one(line_id: str, speaker: str, text: str, audio_dir: Path) -> Path:
    cfg = CHARACTER_VOICES[speaker]
    key = hashlib.sha256(f"{text}|{cfg['voice']}|{cfg['rate']}|{cfg['pitch']}".encode()).hexdigest()[:16]
    mp3 = audio_dir / f"{line_id}-{key}.mp3"
    wav = audio_dir / f"{line_id}.wav"
    if not mp3.exists() or mp3.stat().st_size <= 1000:
        for attempt in range(5):
            try:
                await asyncio.wait_for(
                    edge_tts.Communicate(text=text, voice=cfg["voice"], rate=cfg["rate"], pitch=cfg["pitch"]).save(str(mp3)),
                    timeout=45,
                )
                if mp3.exists() and mp3.stat().st_size > 1000:
                    break
            except Exception:
                if attempt == 4:
                    raise
                # edge-tts IP throttling is sticky — short backoff never outlasts it.
                # 8/20/40/80s exponential + jitter gives the throttle window time to reset
                await asyncio.sleep(8 * (2 ** attempt) + (attempt * 3) % 7)
    trim = (
        "aresample=48000,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
        "areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
        "areverse"
    )
    run([ffmpeg_bin(), "-y", "-nostats", "-loglevel", "error", "-i", str(mp3), "-af", trim, "-c:a", "pcm_s16le", str(wav)])
    return wav


def synthesize_tick_sounds(audio_dir: Path) -> None:
    """ffmpeg-synthesized countdown ticks + completion ding (per AGENTS.md sound resolution)."""
    tick = audio_dir / "tick.wav"
    if not tick.exists():
        run([ffmpeg_bin(), "-y", "-nostats", "-loglevel", "error",
             "-f", "lavfi", "-i", "sine=frequency=1050:duration=0.07",
             "-af", "volume=0.5,afade=t=out:st=0.02:d=0.05", "-c:a", "pcm_s16le", str(tick)])
    ding = audio_dir / "ding.wav"
    if not ding.exists():
        run([ffmpeg_bin(), "-y", "-nostats", "-loglevel", "error",
             "-f", "lavfi", "-i", "sine=frequency=1568:duration=0.5",
             "-af", "volume=0.55,afade=t=out:st=0.08:d=0.42", "-c:a", "pcm_s16le", str(ding)])


async def main(script_path: Path) -> None:
    script = json.loads(script_path.read_text())
    production_dir = script_path.parent
    audio_dir = ROOT / "remotion" / "public" / "audio" / "format"
    audio_dir.mkdir(parents=True, exist_ok=True)
    synthesize_tick_sounds(audio_dir)

    # synthesize every line first
    jobs = []
    for si, scene in enumerate(script["scenes"]):
        for li, line in enumerate(scene["lines"]):
            line_id = f"s{si:02d}-l{li:02d}"
            jobs.append((line_id, line["speaker"], line["text"]))
    wavs = {}
    sem = asyncio.Semaphore(3)

    async def one(line_id, speaker, text):
        async with sem:
            wavs[line_id] = await synthesize_one(line_id, speaker, text, audio_dir)

    await asyncio.gather(*(one(*j) for j in jobs))

    # lay out the timeline from measured durations
    clock = INTRO_PAD
    timed_scenes = []
    timed_lines = []
    for si, scene in enumerate(script["scenes"]):
        scene_start = clock
        countdown = scene.get("countdown_seconds", 0)
        cd_start = None
        for li, line in enumerate(scene["lines"]):
            # in countdown scenes the clock pauses after the FIRST line (the prompt);
            # the countdown runs, then remaining lines (the reveal) play after it
            if countdown and li == 1 and cd_start is None:
                cd_start = clock - GAP_AFTER_LINE + 0.3
                clock = cd_start + countdown + COUNTDOWN_EXTRA_TAIL
            line_id = f"s{si:02d}-l{li:02d}"
            dur = audio_duration(wavs[line_id])
            timed_lines.append({
                "id": line_id,
                "scene": si,
                "speaker": line["speaker"],
                "text": line["text"],
                "file": f"audio/format/{line_id}.wav",
                "start": round(clock, 3),
                "duration": round(dur, 3),
                "end": round(clock + dur, 3),
            })
            clock += dur + GAP_AFTER_LINE
        if countdown and cd_start is None:
            # single-line countdown scenes (thinking_pause): countdown follows the prompt
            cd_start = clock - GAP_AFTER_LINE + 0.3
            clock = cd_start + countdown + COUNTDOWN_EXTRA_TAIL
        timed_scenes.append({
            "index": si,
            "type": scene["type"],
            "start": round(scene_start, 3),
            "end": round(clock + GAP_BEFORE_SCENE - GAP_AFTER_LINE, 3),
            "countdown_start": round(cd_start, 3) if cd_start else None,
            "countdown_seconds": countdown,
        })
        clock += GAP_BEFORE_SCENE - GAP_AFTER_LINE

    total = clock + 0.8
    payload = {
        "meta": script["meta"],
        "learning_objectives": script["learning_objectives"],
        "characters": script["characters"],
        "progress_items": script["progress_items"],
        "scenes": script["scenes"],
        "timing": {
            "fps": FPS,
            "total_seconds": round(total, 3),
            "duration_frames": round(total * FPS),
            "scenes": timed_scenes,
            "lines": timed_lines,
        },
    }

    gen_dir = ROOT / "remotion" / "src" / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    # embed the direction brief when present so the renderer can consume acting/sfx cues
    direction_path = production_dir / "direction.json"
    if direction_path.exists():
        payload["direction"] = json.loads(direction_path.read_text())
    overrides_path = production_dir / "layout-overrides.json"
    if overrides_path.exists():
        payload["layout_overrides"] = json.loads(overrides_path.read_text())
    ts = "// Generated by tools/generate_format_audio.py; do not edit manually.\n"
    ts += "export const scriptData = " + json.dumps(payload, indent=2) + " as const;\n"
    (gen_dir / "format-script.ts").write_text(ts)
    (production_dir / "timing.json").write_text(json.dumps(payload["timing"], indent=2))
    print(json.dumps({"total_seconds": round(total, 1), "frames": round(total * FPS),
                      "lines": len(timed_lines), "scenes": len(timed_scenes)}, indent=2))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/percentages-production/scenes-script.json")))
