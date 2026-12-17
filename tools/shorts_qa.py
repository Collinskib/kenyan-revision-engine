"""Independent quality gate for vertical educational Shorts."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image, ImageStat  # noqa: E402
import learning_db  # noqa: E402


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)
    ], text=True)
    return json.loads(out)


def add(defects, severity, check, detail):
    defects.append({"severity": severity, "check": check, "detail": detail})


def stream(info, kind):
    return next((s for s in info.get("streams", []) if s.get("codec_type") == kind), {})


def blackdetect(video):
    p = subprocess.run([
        "ffmpeg", "-i", str(video), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-"
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return re.findall(r"black_start:[^ \n]+", p.stderr)


def first_frame_stats(video, out_png):
    subprocess.run(["ffmpeg", "-y", "-i", str(video), "-frames:v", "1", str(out_png)],
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    im = Image.open(out_png).convert("RGB").resize((64, 114))
    stat = ImageStat.Stat(im)
    return {"mean_brightness": sum(stat.mean) / 3, "contrast": sum(stat.stddev) / 3}


def read_cues(path):
    if not path.exists():
        return []
    txt = path.read_text(encoding="utf-8")
    return [b for b in re.split(r"\n\s*\n", txt.strip()) if "-->" in b]


def qa_short(manifest_path):
    manifest_path = Path(manifest_path)
    work = manifest_path.parent
    manifest = json.loads(manifest_path.read_text())
    script = json.loads(Path(manifest["script_path"]).read_text())
    video = Path(manifest["video_path"])
    defects = []
    warnings = []

    if not video.exists() or video.stat().st_size < 100_000:
        add(defects, "P0", "missing-video", f"missing or tiny video: {video}")
        info = {"streams": [], "format": {}}
    else:
        info = probe(video)

    fmt = info.get("format", {})
    vs = stream(info, "video")
    aus = stream(info, "audio")
    duration = float(fmt.get("duration") or 0)
    width, height = int(vs.get("width") or 0), int(vs.get("height") or 0)
    fps = eval(vs.get("avg_frame_rate", "0/1")) if vs.get("avg_frame_rate") else 0

    if (width, height) != (1080, 1920):
        add(defects, "P0", "resolution", f"got {width}x{height}, expected 1080x1920")
    if abs(fps - 30) > 0.05:
        add(defects, "P1", "fps", f"got {fps}, expected 30")
    if not 44.5 <= duration <= 59.5:
        add(defects, "P0", "duration", f"{duration:.2f}s outside 45-59s target")
    if vs.get("codec_name") != "h264":
        add(defects, "P1", "video-codec", f"got {vs.get('codec_name')}, expected h264")
    if not aus:
        add(defects, "P0", "audio-missing", "no audio stream")
    elif int(aus.get("sample_rate") or 0) != 48000:
        add(defects, "P1", "audio-rate", f"got {aus.get('sample_rate')}, expected 48000")

    # Educational checks.
    options = script.get("options") or {}
    correct = script.get("correct_answer")
    answer_text = script.get("answer_text")
    if correct and correct not in options:
        add(defects, "P0", "answer-letter", f"correct letter {correct} not present in options")
    if correct and options.get(correct) != answer_text:
        add(defects, "P0", "answer-mismatch", f"answer_text={answer_text!r} but option {correct}={options.get(correct)!r}")
    if script.get("format") in {"exam_challenge", "visual_id"} and len(options) != 4:
        add(defects, "P0", "options", f"expected 4 options, got {len(options)}")
    explanation = " ".join(s.get("text", "") for s in script.get("sections", []) if s.get("kind") in {"explanation", "mistake"})
    if script.get("format") != "rapid_fire" and len(explanation) < 60:
        add(defects, "P1", "explanation-thin", "explanation is missing or too short")
    tail = re.sub(r"[.!?]+$", "", explanation.strip().lower()).rsplit(" ", 1)[-1]
    if tail in {"into", "and", "or", "the", "a", "an", "of", "to", "with", "by", "because"}:
        add(defects, "P0", "explanation-truncated", f"explanation appears to end on incomplete word {tail!r}")
    if not script.get("question"):
        add(defects, "P0", "question-missing", "script has no question/concept text")

    # Pacing, first-frame and captions.
    timeline = manifest.get("timeline", [])
    hook = next((x for x in timeline if x.get("kind") == "hook"), None)
    if hook and hook["duration"] > 7:
        warnings.append({"check": "hook-long", "detail": f"hook is {hook['duration']:.1f}s"})
    countdown = sum(x["duration"] for x in timeline if x.get("kind") == "countdown")
    if script.get("format") in {"exam_challenge", "visual_id"} and abs(countdown - 5) > 0.2:
        add(defects, "P1", "countdown", f"countdown is {countdown:.1f}s, expected 5s")
    cues = read_cues(Path(manifest.get("captions_path", "")))
    if len(cues) < 8:
        add(defects, "P1", "captions-sparse", f"only {len(cues)} caption cues")
    # SRT timestamps are hh:mm:ss,ms; use regex for robust end-time validation.
    ends = []
    for cue in cues:
        mt = re.search(r"(\d+):(\d+):(\d+),(\d+)\s*-->\s*(\d+):(\d+):(\d+),(\d+)", cue)
        if mt:
            g = [int(x) for x in mt.groups()]
            ends.append(g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000)
    if duration and ends and max(ends) > duration + 0.35:
        add(defects, "P1", "captions-overrun", f"last caption ends at {max(ends):.2f}s in a {duration:.2f}s video")
    if video.exists():
        stats = first_frame_stats(video, work / "qa-first-frame.png")
        if stats["mean_brightness"] < 15:
            add(defects, "P0", "black-first-frame", "first frame is effectively black")
        if stats["contrast"] < 12:
            warnings.append({"check": "first-frame-low-contrast", "detail": str(stats)})
        blacks = blackdetect(video)
        if blacks:
            warnings.append({"check": "blackdetect", "detail": f"{len(blacks)} black intervals detected"})

    score = 100 - 30 * sum(1 for d in defects if d["severity"] == "P0") - 12 * sum(1 for d in defects if d["severity"] == "P1") - 3 * len(warnings)
    score = max(0, score)
    passed = not defects and score >= 85
    report = {
        "content_id": manifest.get("content_id"),
        "video": str(video),
        "duration_s": duration,
        "resolution": [width, height],
        "fps": fps,
        "score": score,
        "passed": passed,
        "defects": defects,
        "warnings": warnings,
        "educational_accuracy_guardrail": "QA verifies consistency with the verified answer source; it never invents corrections.",
    }
    out = work / "qa-report.json"
    out.write_text(json.dumps(report, indent=2))
    try:
        conn = learning_db.connect()
        conn.execute("UPDATE shorts_content SET status=?, updated_at=datetime('now') WHERE content_id=?",
                     ("qa-passed" if passed else "qa-failed", manifest.get("content_id")))
        conn.commit(); conn.close()
    except Exception:
        pass
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    args = ap.parse_args()
    report = qa_short(args.manifest)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
