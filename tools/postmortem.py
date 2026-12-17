"""Automatic postmortem — run after EVERY production.

Asks the machine-checkable questions, then prompts the agent to record what it
fixed manually. Every manual intervention during a production is a pipeline bug.

Usage: python3 tools/postmortem.py data/<production> [--video path] [--notes "free text"]
Writes: data/<production>/postmortem.json + appends new lessons to data/lessons.jsonl
"""
import json, sys, subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from lessons import add, load

def ffprobe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
                        "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(r.stdout).get("format", {})

def run(workdir, video=None, notes=""):
    work = Path(workdir)
    pm = {"date": datetime.now().isoformat(timespec="seconds"), "production": work.name}
    script = json.loads((work / "scenes-script.json").read_text()) if (work / "scenes-script.json").exists() else None
    if script:
        pm["beats"] = len(script["beats"])
        pm["voice"] = script.get("voice")
        kinds = {}
        for b in script["beats"]:
            k = b.get("visual", {}).get("kind", "none")
            kinds[k] = kinds.get(k, 0) + 1
        pm["visual_kinds"] = kinds
    if video and Path(video).exists():
        fmt = ffprobe(video)
        pm["runtime_s"] = round(float(fmt.get("duration", 0)), 1)
        pm["size_mb"] = round(int(fmt.get("size", 0)) / 1e6, 1)
    # machine-checkable history
    clips = list((work / "clips").glob("*.mp4")) if (work / "clips").exists() else []
    pm["clips_encoded"] = len(clips)
    # TTS retries are visible as .hash files without mp3 or vice versa — count orphans
    audio_d = work / "audio"
    if audio_d.exists():
        mp3s = {p.stem for p in audio_d.glob("*.mp3")}
        pm["tts_files"] = len(mp3s)
    pm["agent_notes"] = notes
    pm["lessons_total"] = len(load())
    out = work / "postmortem.json"
    out.write_text(json.dumps(pm, indent=2))
    print(json.dumps(pm, indent=2))
    print(f"\nwritten: {out}")
    print("\nNOW — agent: record every manual intervention from this production:")
    print("  python3 tools/lessons.py  (then call add() for each defect)")
    print("  Anything you fixed by hand IS a pipeline bug. No intervention is too small.")

if __name__ == "__main__":
    args = sys.argv[1:]
    video = None
    notes = ""
    if "--video" in args:
        i = args.index("--video"); video = args[i+1]; del args[i:i+2]
    if "--notes" in args:
        i = args.index("--notes"); notes = args[i+1]; del args[i:i+2]
    run(args[0] if args else "data/g7kis", video, notes)
