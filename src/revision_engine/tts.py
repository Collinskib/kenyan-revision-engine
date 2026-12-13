from __future__ import annotations

import asyncio
import hashlib
import time
from pathlib import Path
import json

import edge_tts


def normalize_text(text: str, dictionary_path: Path | None = None) -> str:
    if dictionary_path is None:
        dictionary_path = Path(__file__).resolve().parents[2] / "config" / "pronunciation_dictionary.json"
    if dictionary_path.exists():
        replacements = json.loads(dictionary_path.read_text(encoding="utf-8"))
        for source, target in replacements.items():
            if source != target:
                text = text.replace(source, target)
    return text


async def synthesize(text: str, voice: str, output_path: Path, rate: str = "+0%") -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    communicate = edge_tts.Communicate(text=normalize_text(text), voice=voice, rate=rate)
    await communicate.save(str(output_path))


def cache_key(text: str, voice: str, rate: str) -> str:
    return hashlib.sha256(f"{text}|{voice}|{rate}".encode("utf-8")).hexdigest()


def is_fresh(target: Path, key: str) -> bool:
    marker = target.with_suffix(target.suffix + ".hash")
    return target.exists() and target.stat().st_size >= 1000 and marker.exists() and marker.read_text().strip() == key


def synthesize_sections(sections: list[dict], voice: str, fallback_voice: str, out_dir: Path, rate: str = "+0%") -> list[Path]:
    paths = []
    for index, section in enumerate(sections, start=1):
        target = out_dir / f"{index:02d}-{section['id']}.mp3"
        key = cache_key(section["text"], voice, rate)
        if not is_fresh(target, key):
            last_error = None
            for attempt in range(4):
                try:
                    asyncio.run(synthesize(section["text"], voice if attempt < 2 else fallback_voice, target, rate=rate))
                    break
                except Exception as exc:
                    last_error = exc
                    time.sleep(2 + attempt * 2)
            else:
                raise RuntimeError(f"TTS failed for section {section['id']}: {last_error}")
            target.with_suffix(target.suffix + ".hash").write_text(key, encoding="utf-8")
            time.sleep(0.8)
        paths.append(target)
    return paths
