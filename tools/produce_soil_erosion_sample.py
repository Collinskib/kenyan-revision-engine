#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from revision_engine.cartoonplay import produce_soil_sample


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",default="data/soil-erosion-play")
    parser.add_argument("--force-tts",action="store_true")
    args=parser.parse_args()
    result=produce_soil_sample(Path(args.out),force_tts=args.force_tts)
    print(json.dumps({"final":result["final"],"duration":round(result["duration"],2),"srt":result["srt"]},indent=2))


if __name__=="__main__":
    main()
