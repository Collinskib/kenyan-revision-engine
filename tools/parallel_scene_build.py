"""Parallel preparation/encoding wrapper for scenevideo productions.

The serial renderer spends much of its wall time waiting on edge-tts, Pixabay
downloads and single ffmpeg processes. This wrapper preserves the same output
layout and cache semantics, but prepares independent beats concurrently and
encodes missing clips with a small worker pool. It then calls scenevideo.build,
which skips existing clips and performs the normal caption/final encode pass.
"""
import argparse
import concurrent.futures
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "revision_engine"))
import scenevideo  # noqa: E402


def prepare(script_path: Path, root: Path, prep_workers: int, encode_workers: int):
    script = json.loads(script_path.read_text())
    work = script_path.parent
    frames_d = work / "frames"
    audio_d = work / "audio"
    clips_d = work / "clips"
    captions_d = work / "beat-captions"
    cache_d = work / "pixabay_cache"
    clips_d.mkdir(parents=True, exist_ok=True)

    # Prefetch unique visual assets first so concurrent beat preparation never
    # writes the same cache file from two threads.
    visual_jobs = {}
    for beat in script["beats"]:
        visual = beat["visual"]
        if visual["kind"] == "pixabay":
            key = (visual["kind"], visual["query"], visual.get("hit_index", 0))
            visual_jobs[key] = lambda q=visual["query"], hi=visual.get("hit_index", 0): scenevideo.fetch_pixabay_image(q, cache_d, hit_index=hi)
        elif visual["kind"] == "pixabay_video":
            key = (visual["kind"], visual["query"], visual.get("hit_index", 0))
            visual_jobs[key] = lambda q=visual["query"], hi=visual.get("hit_index", 0): scenevideo.fetch_pixabay_video(q, cache_d, hit_index=hi)
    if visual_jobs:
        print(f"prefetching {len(visual_jobs)} unique visual assets", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, len(visual_jobs))) as ex:
            list(ex.map(lambda item: item[1](), visual_jobs.items()))

    def prepare_one(item):
        idx, beat = item
        clip_path = clips_d / f"{idx:02d}-{beat['id']}.mp4"
        voice = script.get("voice", "en-KE-ChilembaNeural")
        if scenevideo.clip_cache_valid(clip_path, beat, voice):
            return (idx, beat, clip_path, None, None, None, True, None, None)
        visual_path = None
        visual_video = None
        if beat["visual"]["kind"] == "pixabay":
            visual_path = scenevideo.fetch_pixabay_image(
                beat["visual"]["query"], cache_d, hit_index=beat["visual"].get("hit_index", 0))
        elif beat["visual"]["kind"] == "pixabay_video":
            visual_video, _ = scenevideo.fetch_pixabay_video(
                beat["visual"]["query"], cache_d, hit_index=beat["visual"].get("hit_index", 0))
        frame = scenevideo.render_beat_frame(beat, visual_path, frames_d / f"{idx:02d}-{beat['id']}.png", root)
        if "sfx" in beat:
            audio = (root / beat["sfx"]).resolve()
        else:
            audio = scenevideo.tts(beat["narration"], audio_d / f"{idx:02d}-{beat['id']}.mp3",
                                   voice=script.get("voice", "en-KE-ChilembaNeural"))
        mix_rel = beat.get("mix_sfx") or beat.get("overlay", {}).get("mix_sfx")
        mix = (root / mix_rel).resolve() if mix_rel else None
        caption_srt = scenevideo.write_beat_captions(
            beat, scenevideo.beat_target_duration(audio), captions_d / f"{idx:02d}-{beat['id']}.srt")
        return (idx, beat, clip_path, frame, audio, visual_video, False, mix, caption_srt)

    indexed = list(enumerate(script["beats"], start=1))
    voice = script.get("voice", "en-KE-ChilembaNeural")
    existing = sum(1 for idx, beat in indexed if scenevideo.clip_cache_valid(clips_d / f"{idx:02d}-{beat['id']}.mp4", beat, voice))
    print(f"preparing frames/audio for {len(indexed) - existing} missing clips", flush=True)
    prepared = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=prep_workers) as ex:
        futs = {ex.submit(prepare_one, item): item for item in indexed}
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            prepared.append(fut.result())
            done += 1
            if done % 10 == 0 or done == len(indexed):
                print(f"prepared {done}/{len(indexed)} beats", flush=True)

    # Preparation returns either (idx, beat, clip, None..., skipped=True) or a
    # full encode job. Normalize the tuple shape defensively.
    jobs = []
    for row in prepared:
        if len(row) >= 7 and row[6]:
            continue
        idx, beat, clip_path, frame, audio, visual_video, _skipped, mix, caption_srt = row
        jobs.append((idx, beat, clip_path, frame, audio, visual_video, mix, caption_srt))

    def encode_one(job):
        idx, beat, clip_path, frame, audio, visual_video, mix, caption_srt = job
        scenevideo.encode_beat(frame, audio, clip_path, visual_video=visual_video, mix_sfx=mix, caption_srt=caption_srt)
        scenevideo.write_clip_cache(clip_path, beat, script.get("voice", "en-KE-ChilembaNeural"))
        return idx, beat["id"]

    print(f"encoding {len(jobs)} clips with {encode_workers} workers", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=encode_workers) as ex:
        futs = {ex.submit(encode_one, job): job for job in jobs}
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            idx, bid = fut.result()
            done += 1
            print(f"clip {done}/{len(jobs)} ready: {idx:02d}-{bid}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("output")
    ap.add_argument("--prep-workers", type=int, default=5)
    ap.add_argument("--encode-workers", type=int, default=4)
    args = ap.parse_args()
    script_path = Path(args.script)
    out_path = Path(args.output)
    started = time.time()
    prepare(script_path, ROOT, args.prep_workers, args.encode_workers)
    print(f"parallel preparation finished in {time.time() - started:.1f}s; starting normal final build", flush=True)
    result = scenevideo.build(script_path, ROOT, out_path)
    print(json.dumps({"video": str(result["video"]), "beats": result["beats"], "seconds": time.time() - started}, indent=2), flush=True)


if __name__ == "__main__":
    main()
