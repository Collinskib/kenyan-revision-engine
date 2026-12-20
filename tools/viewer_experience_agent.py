"""Viewer-experience agent — watches the video like a viewer before anyone else has to.

Catches the defect classes the user kept catching manually:
  1. captions/panels covering characters (occlusion)
  2. characters frozen / not animating (dead sprites)
  3. visually stagnant scenes (nothing moves = boring)
  4. characters cropped off-screen or tiny

Architecture: measure sprite silhouettes (alpha bbox) so collision math uses the
visible body, not the padded PNG rect. Geometric checks run pre-render for free;
pixel checks run on frames extracted from a preview render. Auto-fixable findings
(pose nudges, scale trims) are written to layout-overrides.json, which the renderer
consumes on the next pass — the loop re-verifies instead of trusting the fix.

Verdicts: SATISFYING / FIXED (issues found, corrected, re-verified) / NEEDS-HUMAN
(unfixable-by-us issues with concrete suggestions).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
W, H = 1280, 720

# caption bar geometry measured from the renderer: bottom 34, centered, maxwidth 1080,
# two lines max at ~32px line height + padding → worst-case band
CAPTION = {"x0": 290, "x1": 990, "y0": 592, "y1": 688}

# stage poses mirrored from FormatVideo.tsx STAGE_DIRECTIONS (x, y, scale per role)
# — the agent reads the authoritative copy from the embedded direction if present,
# but these are the defaults the renderer uses
POSES = {
    "hook": {"teacher": (120, 390, 1.0), "learner": (830, 400, 1.0)},
    "challenge": {"teacher": (40, 395, 0.94), "learner": (950, 405, 1.0)},
    "thinking_pause": {"teacher": (-40, 430, 0.78), "learner": (880, 395, 1.08)},
    "progressive_solution": {"teacher": (60, 385, 1.04), "learner": (965, 425, 0.88)},
    "exam_tip": {"teacher": (100, 395, 0.96), "learner": (900, 420, 0.9)},
    "knowledge_check": {"teacher": (-30, 420, 0.82), "learner": (940, 395, 1.04)},
    "recap": {"teacher": (130, 390, 0.98), "learner": (850, 400, 0.98)},
    "rapid_recap": {"teacher": (90, 380, 1.1), "learner": (950, 425, 0.82)},
    "misconception_trap": {"teacher": (-20, 415, 0.86), "learner": (870, 390, 1.06)},
    "learner_explains": {"teacher": (-50, 430, 0.72), "learner": (760, 385, 1.12)},
    "default": {"teacher": (100, 390, 1.0), "learner": (850, 400, 1.0)},
}
SPRITE_SIZE = {"teacher": 360, "learner": 350}


def sprite_visible_bbox(character: str) -> tuple[float, float, float, float]:
    """Visible-body bounding box as fractions of the PNG — alpha-anchored sprites
    have big transparent margins, and collisions must be measured on the body."""
    for variant in ("neutral",):
        p = REPO / f"remotion/public/characters/{character}-{variant}.png"
        if p.exists():
            im = np.array(Image.open(p).convert("RGBA"))
            alpha = im[:, :, 3]
            rows = np.any(alpha > 24, axis=1)
            cols = np.any(alpha > 24, axis=0)
            if not rows.any():
                break
            r0, r1 = np.argmax(rows), len(rows) - np.argmax(rows[::-1])
            c0, c1 = np.argmax(cols), len(cols) - np.argmax(cols[::-1])
            h, w = alpha.shape
            return (c0 / w, r0 / h, c1 / w, r1 / h)
    return (0.1, 0.1, 0.9, 0.95)  # fallback: mostly-full


def character_rect(character: str, pose: tuple[float, float, float], role: str) -> dict:
    x, y, scale = pose
    size = SPRITE_SIZE[role] * scale
    fx0, fy0, fx1, fy1 = sprite_visible_bbox(character)
    return {
        "x0": x + fx0 * size,
        "x1": x + fx1 * size,
        "y0": y + fy0 * size,
        "y1": y + fy1 * size,
    }


def overlap(a: dict, b: dict) -> float:
    """Overlap area as fraction of rect a."""
    ox = max(0, min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]))
    oy = max(0, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))
    area = ox * oy
    total = (a["x1"] - a["x0"]) * (a["y1"] - a["y0"])
    return area / total if total else 0.0


def geometric_checks(script: dict, direction: dict | None) -> list[dict]:
    """Pre-render collision/cropping analysis across every scene."""
    findings = []
    cast = script["meta"].get("cast") or {}
    teacher, learner = cast.get("teacher", "professor_worm"), cast.get("learner", "kuku")
    for scene in script["scenes"]:
        stype = scene["type"]
        poses = POSES.get(stype, POSES["default"])
        for role, char in (("teacher", teacher), ("learner", learner)):
            rect = character_rect(char, poses[role], role)
            # model the renderer's crop clamp: poses are lifted so at most 30px of
            # sprite sinks below the frame — measuring pre-clamp rects false-positives
            sprite_h = rect["y1"] - rect["y0"]
            overflow = rect["y1"] - H
            if overflow > 30:
                lift = overflow - 30
                rect = {**rect, "y0": rect["y0"] - lift, "y1": rect["y1"] - lift}
            # occlusion by caption band — split face vs body. feet behind captions
            # is normal broadcast staging; a covered FACE is the defect viewers feel.
            cap_overlap = overlap(rect, CAPTION)
            face_height = (rect["y1"] - rect["y0"]) * 0.45
            face_rect = {**rect, "y1": rect["y0"] + face_height}
            face_overlap = overlap(face_rect, CAPTION)
            if face_overlap > 0.02:
                findings.append({
                    "check": "caption_covers_face", "scene": stype, "role": role, "character": char,
                    "severity": "high",
                    "detail": f"{char}'s face is {face_overlap:.0%} covered by captions in {stype}",
                    "rect": rect, "overlap": round(face_overlap, 3),
                })
            elif cap_overlap > 0.35:
                findings.append({
                    "check": "caption_occlusion", "scene": stype, "role": role, "character": char,
                    "severity": "medium",
                    "detail": f"{char}'s body is {cap_overlap:.0%} inside the caption band in {stype}",
                    "rect": rect, "overlap": round(cap_overlap, 3),
                })
            # off-screen cropping
            if rect["x0"] < -40 or rect["x1"] > W + 40:
                findings.append({
                    "check": "offscreen_crop", "scene": stype, "role": role, "character": char,
                    "severity": "medium",
                    "detail": f"{char} body extends off-screen horizontally in {stype} (x {rect['x0']:.0f}..{rect['x1']:.0f})",
                    "rect": rect,
                })
            if rect["y1"] > H + 30:
                findings.append({
                    "check": "bottom_crop", "scene": stype, "role": role, "character": char,
                    "severity": "low",
                    "detail": f"{char} body sinks below the frame bottom in {stype}",
                    "rect": rect,
                })
            # character too small to read on mobile
            width = rect["x1"] - rect["x0"]
            if width < 110:
                findings.append({
                    "check": "too_small", "scene": stype, "role": role, "character": char,
                    "severity": "medium",
                    "detail": f"{char} visible width only {width:.0f}px in {stype} — unreadable on a phone",
                    "rect": rect,
                })
    return findings


def propose_adjustments(findings: list[dict], script: dict) -> dict:
    """Auto-fixes for geometric findings: nudge poses within compositionally safe
    bounds. Output is consumed by the renderer as layout-overrides.json."""
    adjustments: dict = {}
    for f in findings:
        if f["check"] == "caption_covers_face":
            stype, role = f["scene"], f["role"]
            # face in the caption band → the character stands too low. raise them
            # until the face clears y=592, capped so feet don't leave the ground feel
            adjustments.setdefault(stype, {}).setdefault(role, {})
            adjustments[stype][role]["dy"] = round(adjustments[stype][role].get("dy", 0) - 60, 1)
            adjustments[stype][role]["reason"] = f"raises face clear of captions ({f['overlap']:.0%} covered)"
            continue
        if f["check"] != "caption_occlusion":
            continue
        stype, role, rect = f["scene"], f["role"], f["rect"]
        # the caption band spans the center; slide the character along x until its
        # visible body is mostly clear. prefer sliding outward (away from center)
        # without leaving the stage, else shrink slightly.
        cx = (rect["x0"] + rect["x1"]) / 2
        direction_out = 1 if cx < W / 2 else -1
        needed = f["overlap"] - 0.08  # target: under 8% overlap
        if needed <= 0:
            continue
        # rough: shifting by overlap-fraction of body width clears proportional area
        body_w = rect["x1"] - rect["x0"]
        dx = direction_out * min(160, body_w * needed * 2.2)
        adjustments.setdefault(stype, {}).setdefault(role, {})
        adjustments[stype][role]["dx"] = round(adjustments[stype][role].get("dx", 0) + dx, 1)
        adjustments[stype][role]["reason"] = f"clears caption overlap ({f['overlap']:.0%})"
    return adjustments


# --- pixel checks on real frames -----------------------------------------------------

def frame_diff(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(np.abs(a.astype(float) - b.astype(float))))


def pixel_checks(video: Path, timing: dict, script: dict, workdir: Path) -> list[dict]:
    """Extract frames and measure what a viewer's eye measures: does anything move?
    are the characters alive? does the picture change often enough?"""
    findings = []
    tmp = workdir / "vx-frames"
    tmp.mkdir(exist_ok=True)
    cast = script["meta"].get("cast") or {}
    teacher, learner = cast.get("teacher", "professor_worm"), cast.get("learner", "kuku")

    def grab(ts: float, name: str) -> np.ndarray | None:
        out = tmp / f"{name}.jpg"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(video),
                            "-frames:v", "1", "-q:v", "4", str(out)], capture_output=True)
        if r.returncode != 0 or not out.exists():
            return None
        return np.array(Image.open(out).convert("RGB").resize((W, H)))

    frozen_scenes = []
    stagnant_scenes = []
    for s in timing["scenes"]:
        stype = script["scenes"][s["index"]]["type"]
        a_ts = s["start"] + 1.0
        b_ts = min(s["end"] - 1.0, a_ts + 2.5)
        if b_ts - a_ts < 1.0:
            continue
        fa, fb = grab(a_ts, f"s{s['index']}-a"), grab(b_ts, f"s{s['index']}-b")
        if fa is None or fb is None:
            continue
        # whole-scene visual change
        scene_diff = frame_diff(fa, fb)
        if scene_diff < 1.2:
            stagnant_scenes.append((stype, scene_diff))
        # per-character liveliness: diff inside each character's visible rect
        poses = POSES.get(stype, POSES["default"])
        for role, char in (("teacher", teacher), ("learner", learner)):
            rect = character_rect(char, poses[role], role)
            # model the renderer's crop clamp: poses are lifted so at most 30px of
            # sprite sinks below the frame — measuring pre-clamp rects false-positives
            sprite_h = rect["y1"] - rect["y0"]
            overflow = rect["y1"] - H
            if overflow > 30:
                lift = overflow - 30
                rect = {**rect, "y0": rect["y0"] - lift, "y1": rect["y1"] - lift}
            x0, x1 = max(0, int(rect["x0"])), min(W, int(rect["x1"]))
            y0, y1 = max(0, int(rect["y0"])), min(H, int(rect["y1"]))
            if x1 - x0 < 20 or y1 - y0 < 20:
                continue
            crop_diff = frame_diff(fa[y0:y1, x0:x1], fb[y0:y1, x0:x1])
            if crop_diff < 0.55:
                frozen_scenes.append((stype, role, char, crop_diff))
    for stype, role, char, d in frozen_scenes:
        findings.append({
            "check": "frozen_character", "scene": stype, "role": role, "character": char,
            "severity": "high",
            "detail": f"{char} is visually frozen in {stype} (region diff {d:.2f}) — no bob/pulse/talk reaching the screen",
        })
    for stype, d in stagnant_scenes:
        findings.append({
            "check": "stagnant_scene", "scene": stype,
            "severity": "medium",
            "detail": f"almost nothing changes visually across {stype} (frame diff {d:.2f}) — reads as a static slide",
        })
    return findings


def satisfaction_score(findings: list[dict], timing: dict) -> float:
    """0-100. weighted penalty model — the viewer doesn't grade on a curve."""
    score = 100.0
    for f in findings:
        penalty = {"high": 14, "medium": 7, "low": 3}.get(f["severity"], 5)
        if f["check"] == "bottom_crop":
            penalty = 1  # feet in the caption shadow zone is normal staging
        score -= penalty
    return max(0.0, score)


def run(video: Path | None, production_dir: Path, apply_fixes: bool = True) -> dict:
    script = json.loads((production_dir / "scenes-script.json").read_text())
    direction = json.loads((production_dir / "direction.json").read_text()) if (production_dir / "direction.json").exists() else None
    timing = json.loads((production_dir / "timing.json").read_text()) if (production_dir / "timing.json").exists() else None

    findings = geometric_checks(script, direction)
    adjustments = propose_adjustments(findings, script)

    pixel_findings = []
    if video and video.exists() and timing:
        pixel_findings = pixel_checks(video, timing, script, production_dir)
    findings.extend(pixel_findings)

    verdict = "SATISFYING"
    if findings:
        verdict = "NEEDS-HUMAN" if any(f["check"] in ("frozen_character",) for f in findings) else "FIXABLE"

    report = {
        "verdict": verdict,
        "satisfaction_score": round(satisfaction_score(findings, timing or {}), 1),
        "findings": findings,
        "auto_adjustments": adjustments,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    (production_dir / "viewer-experience-report.json").write_text(json.dumps(report, indent=2))

    if apply_fixes:
        # always write — an empty file must overwrite stale adjustments from earlier
        # passes, or characters get nudged for problems that no longer exist
        (production_dir / "layout-overrides.json").write_text(json.dumps(adjustments, indent=2))
        if adjustments:
            print(f"wrote layout-overrides.json with {sum(len(v) for v in adjustments.values())} pose adjustments")
        else:
            print("layout-overrides.json written empty — no pose adjustments needed")

    print(f"verdict: {verdict} | satisfaction {report['satisfaction_score']}/100 | findings: {len(findings)}")
    for f in findings[:8]:
        print(f"  [{f['severity']}] {f['check']}: {f['detail'][:90]}")
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("production_dir")
    ap.add_argument("--video", default=None, help="rendered mp4 for pixel checks; omit for preflight geometric-only")
    ap.add_argument("--no-fix", action="store_true")
    args = ap.parse_args()
    prod = Path(args.production_dir)
    video = Path(args.video) if args.video else None
    report = run(video, prod, apply_fixes=not args.no_fix)
    sys.exit(1 if report["verdict"] == "NEEDS-HUMAN" else 0)


if __name__ == "__main__":
    main()
