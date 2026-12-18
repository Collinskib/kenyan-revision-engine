#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from revision_engine.cartoonplay import load_episode, produce_character_play, produce_soil_sample, validate_soil_curriculum


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",default="data/soil-erosion-play")
    parser.add_argument("--force-tts",action="store_true")
    parser.add_argument("--episode",help="optional validated episode JSON produced by the Kaggle script worker")
    args=parser.parse_args()
    if args.episode:
        beats=load_episode(Path(args.episode))
        curriculum_errors=validate_soil_curriculum(beats)
        if curriculum_errors:
            raise SystemExit("episode failed soil curriculum QA: "+"; ".join(curriculum_errors))
        result=produce_character_play(beats,Path(args.out),force_tts=args.force_tts)
    else:
        result=produce_soil_sample(Path(args.out),force_tts=args.force_tts)
    print(json.dumps({"final":result["final"],"duration":round(result["duration"],2),"srt":result["srt"]},indent=2))


if __name__=="__main__":
    main()
