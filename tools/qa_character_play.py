#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True).stdout


def ffprobe(path):
    return json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))


def main():
    work=Path(sys.argv[1] if len(sys.argv)>1 else "data/soil-erosion-play")
    video=work/"soil-erosion-revision-play-sample.mp4"
    manifest=work/"production-manifest.json"
    srt=work/"soil-erosion-play.srt"
    errors=[]
    for path in [video,manifest,srt,work/"upload-metadata.json",work/"soil-erosion-thumbnail.png"]:
        if not path.exists() or path.stat().st_size<100:
            errors.append(f"missing or tiny required file: {path}")
    if errors:
        print(json.dumps({"passed":False,"errors":errors},indent=2))
        return 1
    info=ffprobe(video)
    duration=float(info["format"]["duration"])
    streams=info["streams"]
    v=next((x for x in streams if x.get("codec_type")=="video"),{})
    a=next((x for x in streams if x.get("codec_type")=="audio"),{})
    if not (60<=duration<=180): errors.append(f"unexpected duration {duration}")
    if (v.get("width"),v.get("height"))!=(1280,720): errors.append(f"unexpected resolution {v.get('width')}x{v.get('height')}")
    if v.get("codec_name")!="h264": errors.append("video codec is not h264")
    if a.get("codec_name")!="aac" or int(a.get("sample_rate",0))!=48000: errors.append("audio is not AAC/48kHz")
    decode=subprocess.run(["ffmpeg","-v","error","-i",str(video),"-f","null","-"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    if decode.returncode: errors.append("ffmpeg decode failed: "+decode.stderr[-500:])
    cues=[x for x in srt.read_text().split("\n\n") if x.strip()]
    if len(cues)<15: errors.append(f"too few captions: {len(cues)}")
    data=json.loads(manifest.read_text())
    text=" ".join(b["text"].lower() for b in data["beats"])
    for term in ["removal","transportation","sheet erosion","rill erosion","gully erosion","mulch","contour","terrace"]:
        if term not in text: errors.append(f"missing curriculum term: {term}")
    speakers={b["speaker"] for b in data["beats"]}
    if len(speakers)<4: errors.append(f"too few speakers: {sorted(speakers)}")
    print(json.dumps({"passed":not errors,"errors":errors,"duration":duration,"captions":len(cues),"speakers":sorted(speakers)},indent=2))
    return 0 if not errors else 1


if __name__=="__main__":
    raise SystemExit(main())
