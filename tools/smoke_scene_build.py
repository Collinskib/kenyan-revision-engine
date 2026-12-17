"""Fast scenevideo smoke test: two captioned beats -> parallel beat encoding -> stream-copied assembly.

This runs in CI without network TTS by pre-seeding tiny synthetic narration audio
and the exact content-hash markers used by scenevideo.tts.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "revision_engine"))
import scenevideo  # noqa: E402
import parallel_scene_build  # noqa: E402

VOICE = "en-KE-ChilembaNeural"


def seed_audio(work: Path, idx: int, beat_id: str, narration: str, seconds: float) -> None:
    audio_d = work / "audio"
    audio_d.mkdir(parents=True, exist_ok=True)
    mp3 = audio_d / f"{idx:02d}-{beat_id}.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(seconds), "-q:a", "9", str(mp3),
    ], check=True, capture_output=True)
    digest = hashlib.sha1(f"{narration}|{VOICE}".encode()).hexdigest()[:10]
    mp3.with_suffix(".hash").write_text(digest)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="scene-smoke-") as td:
        work = Path(td)
        narrations = {
            "intro": "Smoke test. Captions are burned into this short beat.",
            "answer": "The answer is A. Stream copy assembly avoids a second encode.",
        }
        beats = [
            {
                "id": "intro", "narration": narrations["intro"], "visual": {"kind": "none"},
                "overlay": {"kind": "title", "lines": ["SMOKE TEST", "captioned assembly"], "chip": "CI"},
            },
            {
                "id": "answer", "narration": narrations["answer"], "visual": {"kind": "none"},
                "overlay": {"kind": "qanswer", "tag": "QUESTION 1/1", "question": "Smoke question?|A. Correct|B. Wrong", "marks": "", "title": "ANSWER - A", "lines": ["A. Correct", "The fast assembly path keeps captions synchronized."]},
            },
        ]
        seed_audio(work, 1, "intro", narrations["intro"], 1.8)
        seed_audio(work, 2, "answer", narrations["answer"], 1.8)
        script_path = work / "scenes-script.json"
        script_path.write_text(json.dumps({"title": "scene smoke", "voice": VOICE, "beats": beats}))
        out = work / "out.mp4"
        parallel_scene_build.prepare(script_path, ROOT, prep_workers=2, encode_workers=2)
        scenevideo.build(script_path, ROOT, out)
        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out),
        ], text=True).strip()
        duration = float(probe)
        if duration < 3.5:
            raise RuntimeError(f"assembled smoke video too short: {duration}")
        captions = (work / "captions.srt").read_text()
        if "Smoke test" not in captions or "The answer is A" not in captions:
            raise RuntimeError("global caption map missing expected narration")
        if not list((work / "beat-captions").glob("*.srt")):
            raise RuntimeError("per-beat captions were not written")
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "null", "-"], check=True, capture_output=True)
        print(json.dumps({"ok": True, "duration": duration, "video": str(out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
