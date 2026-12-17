"""Competitive intelligence agent for public YouTube education data.

This tool uses official YouTube Data API public metadata. It does not scrape or
assume access to competitors' private retention/CTR analytics. It stores channel,
video and observation evidence in learning.sqlite, then mirrors transparent files
under data/youtube-intelligence/.

Typical use:
  python3 tools/competitive_intelligence.py search "CBC Grade 8 revision Kenya" --category kenyan-cbc --max-results 8
  python3 tools/competitive_intelligence.py add-channel UC... --category kenyan-cbc
  python3 tools/competitive_intelligence.py analyze-channel UC... --max-videos 12
  python3 tools/competitive_intelligence.py report
"""
import argparse
import hashlib
import json
import re
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image, ImageFilter, ImageStat

import intelligence_store
import learning_db
from analytics_report import DATA_API, access_token

ROOT = Path(__file__).resolve().parent.parent
INTEL_ROOT = intelligence_store.INTEL_ROOT

TOKEN = None


def token():
    global TOKEN
    if not TOKEN:
        TOKEN = access_token()
    return TOKEN


def api_get(endpoint, params, tries=4):
    err = None
    for attempt in range(tries):
        try:
            r = requests.get(f"{DATA_API}/{endpoint}", params=params,
                             headers={"Authorization": f"Bearer {token()}"}, timeout=60)
            if r.status_code == 200:
                return r.json(), None
            err = f"HTTP {r.status_code}: {r.text[:240]}"
            # Search quota/permission errors will not heal by immediate retry.
            if r.status_code in (400, 401, 403, 404):
                break
        except Exception as exc:
            err = str(exc)[:240]
        time.sleep(1.5 + attempt)
    return None, err or "unknown-error"


def iso_duration_to_seconds(value):
    if not value:
        return None
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value)
    if not m:
        return None
    days, hours, minutes, seconds = [int(x or 0) for x in m.groups()]
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def int_or_none(value):
    try:
        return int(value)
    except Exception:
        return None


def chunked(items, n):
    for i in range(0, len(items), n):
        yield items[i:i+n]


def video_details(video_ids):
    items = []
    errors = {}
    for ids in chunked(list(dict.fromkeys(video_ids)), 50):
        payload, err = api_get("videos", {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(ids), "maxResults": len(ids),
        })
        if payload is None:
            for vid in ids:
                errors[vid] = err
            continue
        items.extend(payload.get("items", []))
    return items, errors


def channel_details(channel_ids):
    items = []
    errors = {}
    for ids in chunked(list(dict.fromkeys(channel_ids)), 50):
        payload, err = api_get("channels", {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(ids), "maxResults": len(ids),
        })
        if payload is None:
            for cid in ids:
                errors[cid] = err
            continue
        items.extend(payload.get("items", []))
    return items, errors


def resolve_channel(identifier):
    identifier = identifier.strip()
    if identifier.startswith("UC") and len(identifier) > 10:
        payload, err = api_get("channels", {"part": "snippet,statistics,contentDetails", "id": identifier})
    elif identifier.startswith("@"):
        payload, err = api_get("channels", {"part": "snippet,statistics,contentDetails", "forHandle": identifier})
    elif "youtube.com/" in identifier:
        handle = re.search(r"youtube\.com/(@[A-Za-z0-9_.-]+)", identifier)
        channel = re.search(r"youtube\.com/channel/(UC[A-Za-z0-9_-]+)", identifier)
        if channel:
            return resolve_channel(channel.group(1))
        if handle:
            return resolve_channel(handle.group(1))
        return None, "unsupported YouTube channel URL; use a /channel/UC... or @handle URL"
    else:
        payload, err = api_get("channels", {"part": "snippet,statistics,contentDetails", "forHandle": identifier if identifier.startswith("@") else "@" + identifier})
    if payload is None:
        return None, err
    items = payload.get("items") or []
    return (items[0] if items else None), None if items else "channel not found"


def parse_video(item):
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    content = item.get("contentDetails", {})
    title = snippet.get("title") or ""
    description = snippet.get("description") or ""
    return {
        "video_id": item.get("id"),
        "channel_id": snippet.get("channelId"),
        "channel_title": snippet.get("channelTitle"),
        "title": title,
        "description": description,
        "published_at": snippet.get("publishedAt"),
        "duration_s": iso_duration_to_seconds(content.get("duration")),
        "view_count": int_or_none(stats.get("viewCount")),
        "like_count": int_or_none(stats.get("likeCount")),
        "comment_count": int_or_none(stats.get("commentCount")),
        "tags": snippet.get("tags") or [],
        "metrics": {
            "viewsPerDay": None,
            "likeRate": None,
            "commentRate": None,
        },
        "analysis": analyze_metadata(title, description, snippet.get("tags") or [], iso_duration_to_seconds(content.get("duration"))),
    }


def analyze_metadata(title, description, tags, duration_s):
    title_l = title.lower()
    desc_l = description.lower()
    chapter_lines = [ln for ln in description.splitlines() if re.match(r"^\s*(?:\d+:)?\d{1,2}:\d{2}\b", ln)]
    qcount = None
    m = re.search(r"\b(\d{1,3})\s*(?:questions?|qns?|mcqs?)\b", title_l)
    if m:
        qcount = int(m.group(1))
    grade = None
    m = re.search(r"\bgrade\s*(\d{1,2})\b", title_l + " " + desc_l[:500])
    if m:
        grade = m.group(1)
    specificity = {
        "grade": bool(grade),
        "year": bool(re.search(r"\b20\d{2}\b", title_l)),
        "term": bool(re.search(r"\bterm\s*[123]\b", title_l)),
        "answers": any(x in title_l for x in ["with answers", "answers included", "marking scheme", "solved"]),
        "question_count": bool(qcount),
        "exam_body": any(x in title_l for x in ["kcse", "kjsea", "cbc", "end term", "opener", "mock"]),
    }
    active_recall = any(x in title_l for x in ["quiz", "test", "challenge", "can you", "try this", "rapid fire", "practice"])
    question_first = bool(re.match(r"^\s*(?:can you|what|why|how|which|solve|try)\b", title_l))
    education_markers = [
        "grade", "cbc", "kcse", "kjsea", "revision", "exam", "question", "quiz", "test",
        "math", "science", "studies", "lesson", "tutorial", "learn", "education", "answers", "paper",
    ]
    tag_values = [str(t).lower() for t in tags]
    education_hits = [x for x in education_markers if x in title_l or x in desc_l[:800] or x in tag_values]
    learning_markers = [
        "revision", "exam", "question", "quiz", "test", "math", "science", "studies", "lesson",
        "tutorial", "learn", "answers", "paper", "practice", "solve", "challenge",
    ]
    learning_hits = [x for x in learning_markers if x in title_l or x in desc_l[:800] or x in tag_values]
    return {
        "duration_band": "short" if duration_s and duration_s <= 60 else "mid" if duration_s and duration_s < 900 else "long" if duration_s else "unknown",
        "grade": grade,
        "question_count_in_title": qcount,
        "chapter_count_in_description": len(chapter_lines),
        "packaging_specificity_count": sum(1 for v in specificity.values() if v),
        "packaging_specificity": specificity,
        "active_recall_language": active_recall,
        "question_first_title": question_first,
        "tags_count": len(tags),
        "education_relevance_hits": education_hits,
        "education_relevant": bool(education_hits),
        "learning_content_hits": learning_hits,
        "learning_content_relevant": bool(learning_hits),
    }


def fetch_thumbnail(video_id):
    """Download the best available public thumbnail and return its local path."""
    outdir = intelligence_store.INTEL_ROOT / "competitors/video-analysis/thumbnails"
    outdir.mkdir(parents=True, exist_ok=True)
    errors = []
    for quality in ["maxresdefault", "hqdefault"]:
        url = f"https://i.ytimg.com/vi/{video_id}/{quality}.jpg"
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 5000:
                path = outdir / f"{video_id}.jpg"
                path.write_bytes(r.content)
                return path, url, None
            errors.append(f"{quality}: HTTP {r.status_code} or placeholder-sized response")
        except Exception as exc:
            errors.append(f"{quality}: {type(exc).__name__}: {str(exc)[:120]}")
    return None, None, "; ".join(errors)


def analyze_thumbnail(path):
    """Extract cautious visual-salience features from a thumbnail.

    These features are evidence for review, not proof of why a thumbnail worked.
    OCR/face/brand-layout interpretation requires a separate vision-capable review.
    """
    try:
        img = Image.open(path).convert("RGB")
        img.thumbnail((640, 360))
        gray = img.convert("L")
        hsv = img.convert("HSV")
        gray_stat = ImageStat.Stat(gray)
        hsv_stat = ImageStat.Stat(hsv)
        edges = gray.filter(ImageFilter.FIND_EDGES)
        edge_mean = ImageStat.Stat(edges).mean[0]
        small = img.resize((64, 36))
        colors = small.quantize(colors=8).convert("RGB").getcolors(64 * 36)
        dominant = sorted(colors or [], reverse=True)[:4]
        return {
            "available": True,
            "size": list(Image.open(path).size),
            "brightness_mean": round(gray_stat.mean[0], 2),
            "contrast_std": round(gray_stat.stddev[0], 2),
            "saturation_mean": round(hsv_stat.mean[1], 2),
            "edge_intensity": round(edge_mean, 2),
            "visual_salience_score": round((gray_stat.stddev[0] / 64) + (hsv_stat.mean[1] / 255) + (edge_mean / 64), 3),
            "dominant_colors": [{"count": c, "rgb": list(rgb)} for c, rgb in dominant],
        }
    except Exception as exc:
        return {"available": False, "error": f"{type(exc).__name__}: {str(exc)[:160]}"}


def fetch_thumbnails(video_ids, max_videos=8):
    out = {}
    errors = {}
    for vid in list(video_ids)[:max_videos]:
        path, url, err = fetch_thumbnail(vid)
        if path:
            out[vid] = {"path": str(path), "url": url, "analysis": analyze_thumbnail(path)}
        else:
            errors[vid] = err
    return out, errors


def fetch_transcript(video_id, languages=("en",), max_segments=None):
    """Fetch a public transcript when YouTube exposes one.

    This uses the public transcript endpoint through youtube-transcript-api. If
    captions are unavailable, auto-generated captions are disabled, or YouTube
    rate-limits the request, the failure is returned honestly and no content is
    fabricated.
    """
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id, languages=list(languages))
        segments = [{"text": x.text, "start": float(x.start), "duration": float(x.duration)} for x in fetched]
    except ModuleNotFoundError as exc:
        # Many operational commands in this repository are intentionally run as
        # `python3 tools/...` while project dependencies live in `.venv`. Use the
        # project interpreter as a small subprocess fallback instead of making
        # transcript analysis silently unavailable.
        venv_python = ROOT / ".venv" / "bin" / "python"
        if not venv_python.exists():
            return None, f"{type(exc).__name__}: {str(exc)[:240]}"
        code = """
import json, sys
try:
    from youtube_transcript_api import YouTubeTranscriptApi
    fetched = YouTubeTranscriptApi().fetch(sys.argv[1], languages=sys.argv[2].split(','))
    print(json.dumps({'segments': [{'text': x.text, 'start': float(x.start), 'duration': float(x.duration)} for x in fetched]}))
except Exception as exc:
    print(json.dumps({'error': type(exc).__name__ + ': ' + str(exc)[:240]}))
"""
        try:
            proc = subprocess.run([str(venv_python), "-c", code, video_id, ",".join(languages)],
                                  capture_output=True, text=True, timeout=60)
            payload = json.loads(proc.stdout.strip().splitlines()[-1]) if proc.stdout.strip() else {}
            if payload.get("segments") is not None:
                segments = payload["segments"]
            else:
                return None, payload.get("error") or (proc.stderr.strip()[:240] if proc.stderr else "transcript subprocess failed")
        except Exception as sub_exc:
            return None, f"{type(sub_exc).__name__}: {str(sub_exc)[:240]}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {str(exc)[:240]}"
    if max_segments:
        segments = segments[:max_segments]
    return segments, None


def transcript_text_before(segments, seconds):
    return " ".join(x["text"] for x in segments if x.get("start", 0) < seconds)


def analyze_transcript(segments, duration_s=None):
    if not segments:
        return {"available": False}
    total_text = " ".join(x["text"] for x in segments)
    lower = total_text.lower()
    first30 = transcript_text_before(segments, 30).lower()
    first60 = transcript_text_before(segments, 60).lower()
    end_text = " ".join(x["text"] for x in segments if duration_s and x.get("start", 0) > max(0, duration_s - 45)).lower()
    words = len(re.findall(r"\b\w+\b", total_text))
    duration_minutes = (duration_s or max(x.get("start", 0) + x.get("duration", 0) for x in segments)) / 60
    prediction_patterns = [
        r"\bpause\b", r"try (?:it|this|to solve)", r"your turn", r"before i (?:reveal|show|tell)",
        r"what do you think", r"comment your answer", r"choose your answer", r"write down your answer",
    ]
    distractor_patterns = [
        r"why (?:is|isn'?t|are|aren'?t).{0,80}(?:wrong|incorrect|not correct)",
        r"(?:option|choice) [abcd].{0,120}(?:wrong|incorrect|not correct)",
        r"eliminate", r"not the best answer", r"why the other",
    ]
    visual_patterns = [r"look at", r"as you can see", r"diagram", r"picture", r"compare", r"example", r"let me show"]
    cta_patterns = [r"subscribe", r"follow (?:me|the channel)", r"like (?:this|the) video", r"share"]
    def count(patterns, text):
        return sum(len(re.findall(p, text)) for p in patterns)
    question_marks = total_text.count("?")
    you_count = len(re.findall(r"\byou\b", lower))
    opening_question = bool(re.search(r"\?|can you|what is|why is|solve|choose|try", first30))
    interactive_opening_cues = len(re.findall(
        r"can you|solve this|choose (?:your answer|a|b|c|d)|try (?:it|this|to solve)|your turn|pause|comment your answer|write down your answer|what do you think",
        first60,
    ))
    channel_orientation = bool(re.search(r"welcome|my name|this channel|in this video|today we", first30))
    analysis = {
        "available": True,
        "segments": len(segments),
        "estimated_words_per_minute": round(words / max(duration_minutes, 0.1), 1),
        "question_marks_per_minute": round(question_marks / max(duration_minutes, 0.1), 2),
        "direct_address_count": you_count,
        "opening_type": "question-or-challenge-first" if opening_question else "orientation-first" if channel_orientation else "unclear",
        "interactive_opening_cues": interactive_opening_cues,
        "prediction_pause_cues": count(prediction_patterns, lower),
        "distractor_explanation_cues": count(distractor_patterns, lower),
        "visual_cue_count": count(visual_patterns, lower),
        "cta_in_first_30": count(cta_patterns, first30),
        "cta_in_final_45": count(cta_patterns, end_text),
        "first_30s_excerpt": first30[:500],
        "first_60s_excerpt": first60[:900],
    }
    return analysis


def age_days(published_at):
    if not published_at:
        return None
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        return max(0, (datetime.now(timezone.utc) - dt).days)
    except Exception:
        return None


def finalize_metrics(row, subscriber_count=None):
    views = row.get("view_count") or 0
    likes = row.get("like_count")
    comments = row.get("comment_count")
    days = age_days(row.get("published_at"))
    metrics = row.setdefault("metrics", {})
    if days is not None:
        metrics["viewsPerDay"] = round(views / max(days, 1), 3)
    if likes is not None and views:
        metrics["likeRate"] = round(likes / views, 5)
    if comments is not None and views:
        metrics["commentRate"] = round(comments / views, 5)
    if subscriber_count:
        metrics["viewsPerSubscriber"] = round(views / subscriber_count, 4)
    return row


def obs_id(*parts):
    raw = "|".join(str(p) for p in parts)
    return "obs-" + hashlib.sha256(raw.encode()).hexdigest()[:14]


def infer_observations(row, channel_median_views=None, subscriber_count=None, comments=None):
    observations = []
    a = row.get("analysis") or {}
    views = row.get("view_count") or 0
    evidence_base = {
        "video_id": row.get("video_id"), "channel_id": row.get("channel_id"), "channel_title": row.get("channel_title"),
        "title": row.get("title"), "published_at": row.get("published_at"), "view_count": views,
        "duration_s": row.get("duration_s"), "features": a,
    }
    if a.get("learning_content_relevant") is False or (a.get("learning_content_relevant") is None and a.get("education_relevant") is False):
        return []
    outlier = row.get("outperform_score") or 0
    replicated = channel_median_views is not None
    confidence = "medium" if replicated and outlier >= 1.25 else "low"

    if a.get("packaging_specificity_count", 0) >= 3 and views:
        observations.append(("packaging-specificity",
            "Highly specific exam packaging combines grade, term/year, answer promise or question count rather than generic revision wording.",
            {**evidence_base, "outperform_score": outlier}, confidence))
    if a.get("active_recall_language"):
        observations.append(("format-active-recall",
            "The packaging frames revision as a challenge or learner activity rather than a passive lecture.",
            {**evidence_base, "outperform_score": outlier}, confidence))
    elif a.get("question_first_title"):
        observations.append(("packaging-question-first-title",
            "The title is phrased as a learner-facing question, but metadata alone does not prove an interactive active-recall format.",
            {**evidence_base, "outperform_score": outlier}, "low"))
    if a.get("chapter_count_in_description", 0) >= 4 and (row.get("duration_s") or 0) > 600:
        observations.append(("structure-chaptered-walkthrough",
            "Long revision videos use explicit chaptered navigation so learners can reach relevant questions without abandoning the lesson.",
            {**evidence_base, "chapter_count": a.get("chapter_count_in_description"), "outperform_score": outlier}, confidence))
    if a.get("duration_band") == "short" and (a.get("active_recall_language") or a.get("question_count_in_title")):
        observations.append(("format-short-challenge",
            "Short-form educational videos compress a single challenge or rapid question set into an immediately understandable package.",
            {**evidence_base, "outperform_score": outlier}, confidence))
    if (row.get("duration_s") or 0) >= 1200 and a.get("question_count_in_title"):
        observations.append(("format-comprehensive-walkthrough",
            "Comprehensive walkthroughs promise a complete question set and use duration as a study-resource feature rather than hiding it.",
            {**evidence_base, "outperform_score": outlier}, confidence))

    transcript = a.get("transcript") or {}
    if transcript.get("available"):
        transcript_evidence = {
            **evidence_base,
            "outperform_score": outlier,
            "transcript_analysis": {k: v for k, v in transcript.items() if not k.endswith("excerpt")},
            "first_30s_excerpt": transcript.get("first_30s_excerpt"),
        }
        metadata_supports_recall = a.get("active_recall_language") or a.get("question_first_title")
        if transcript.get("opening_type") == "question-or-challenge-first" and (metadata_supports_recall or transcript.get("interactive_opening_cues", 0) > 0):
            observations.append(("format-active-recall",
                "Transcript analysis supports a question/challenge-led opening rather than a long channel introduction.",
                transcript_evidence, "medium"))
        if transcript.get("prediction_pause_cues", 0) >= 1:
            observations.append(("pedagogy-prediction-pause",
                "Transcript analysis shows explicit prompts for learners to pause, try the question or commit to an answer before the reveal.",
                transcript_evidence, "medium"))
        if transcript.get("distractor_explanation_cues", 0) >= 1:
            observations.append(("pedagogy-distractor-explanation",
                "Transcript analysis shows the explanation addresses wrong options or elimination rather than only stating the correct answer.",
                transcript_evidence, "medium"))
        if transcript.get("visual_cue_count", 0) >= 2:
            observations.append(("presentation-visual-cueing",
                "Transcript analysis repeatedly references visual examples, diagrams, comparisons or demonstrations, suggesting explanation is visually anchored.",
                transcript_evidence, "medium"))
        if transcript.get("cta_in_final_45", 0) > transcript.get("cta_in_first_30", 0):
            observations.append(("cta-end-loaded",
                "Transcript analysis places channel promotion near the end rather than interrupting the opening learning hook.",
                transcript_evidence, "low"))

    for theme, count, examples in comment_themes(comments or []):
        observations.append((theme[0], theme[1], {**evidence_base, "comment_count": count, "examples": examples}, "medium" if count >= 2 else "low"))
    return [
        {
            "observation_id": obs_id(row.get("video_id"), typ, text[:80]),
            "channel_id": row.get("channel_id"),
            "video_id": row.get("video_id"),
            "observation_type": typ,
            "observation": text,
            "evidence": evidence,
            "confidence": conf,
        }
        for typ, text, evidence, conf in observations
    ]


def comment_themes(comments):
    themes = []
    buckets = {
        "audience-demand-wrong-answers": {
            "text": "Learners explicitly ask for explanations of wrong answers or why distractors are incorrect.",
            "patterns": [r"wrong answer", r"why not", r"why is .* wrong", r"explain .*option", r"distractor"],
        },
        "audience-demand-slower-explanation": {
            "text": "Learners ask for slower, clearer or more step-by-step explanations.",
            "patterns": [r"too fast", r"slow", r"step by step", r"explain again", r"don.?t understand", r"confusing"],
        },
        "audience-demand-more-practice": {
            "text": "Learners request more practice questions, additional papers or follow-up revision videos.",
            "patterns": [r"more questions", r"more practice", r"another paper", r"part 2", r"next paper", r"please do"],
        },
        "audience-appreciation-clarity": {
            "text": "Learners explicitly appreciate clear explanations, suggesting explanation clarity is a differentiator.",
            "patterns": [r"clear explanation", r"well explained", r"i understand", r"easy to understand", r"thank"],
        },
    }
    for key, cfg in buckets.items():
        matches = []
        for c in comments:
            text = (c or "").strip()
            if any(re.search(p, text, re.I) for p in cfg["patterns"]):
                matches.append(text[:240])
        if matches:
            themes.append(((key, cfg["text"]), len(matches), matches[:3]))
    # normalize shape expected by caller: (type,text), count, examples
    return themes


def infer_thumbnail_pattern_observations(rows):
    """Compare thumbnail salience across a channel sample without claiming causality."""
    observations = []
    by_channel = {}
    for row in rows:
        thumb = ((row.get("analysis") or {}).get("thumbnail") or {})
        if thumb.get("available"):
            by_channel.setdefault(row.get("channel_id"), []).append(row)
    for channel_id, items in by_channel.items():
        if len(items) < 3:
            continue
        def performance(row):
            return row.get("outperform_score") or (row.get("metrics") or {}).get("viewsPerDay") or 0
        ordered = sorted(items, key=performance)
        half = max(1, len(ordered) // 2)
        low = ordered[:half]
        high = ordered[-half:]
        def salience(row):
            return ((row.get("analysis") or {}).get("thumbnail") or {}).get("visual_salience_score") or 0
        low_mean = sum(salience(r) for r in low) / len(low)
        high_mean = sum(salience(r) for r in high) / len(high)
        diff = high_mean - low_mean
        if abs(diff) < 0.15:
            continue
        best = high[-1]
        direction = "higher" if diff > 0 else "lower"
        text = ("Higher-performing videos in this channel sample use thumbnails with "
                f"{direction} measured visual salience than lower-performing videos; treat this as a hypothesis about contrast, legibility and composition, not proof.")
        evidence = {
            "channel_id": channel_id,
            "channel_title": best.get("channel_title"),
            "video_id": best.get("video_id"),
            "title": best.get("title"),
            "sample_size": len(items),
            "high_performance_mean_salience": round(high_mean, 3),
            "low_performance_mean_salience": round(low_mean, 3),
            "salience_difference": round(diff, 3),
            "direction": direction,
            "example_thumbnails": [
                {"video_id": r.get("video_id"), "title": r.get("title"),
                 "thumbnail_path": (r.get("analysis") or {}).get("thumbnail_path"),
                 "visual_salience_score": salience(r), "performance": performance(r)}
                for r in ordered[-3:]
            ],
        }
        observations.append({
            "observation_id": obs_id(channel_id, "thumbnail-visual-salience-pattern", round(diff, 2)),
            "channel_id": channel_id,
            "video_id": best.get("video_id"),
            "observation_type": "thumbnail-visual-salience-pattern",
            "observation": text,
            "evidence": evidence,
            "confidence": "low" if len(items) < 6 else "medium",
        })
    return observations


def upsert_channel_record(conn, item, category, active=1, notes=None):
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    row = {
        "channel_id": item.get("id"),
        "channel_title": snippet.get("title"),
        "category": category,
        "url": f"https://www.youtube.com/channel/{item.get('id')}",
        "subscriber_count": int_or_none(stats.get("subscriberCount")),
        "video_count": int_or_none(stats.get("videoCount")),
        "active": active,
        "notes": notes,
    }
    intelligence_store.upsert_competitor(conn, row)
    return row


def store_videos(conn, items, category=None, active=1, notes=None, comments_by_video=None, transcripts_by_video=None, thumbnails_by_video=None):
    channel_ids = [v.get("snippet", {}).get("channelId") for v in items if v.get("snippet", {}).get("channelId")]
    channels, channel_errors = channel_details(channel_ids)
    channel_map = {c.get("id"): c for c in channels}
    subscriber_counts = {cid: int_or_none((c.get("statistics") or {}).get("subscriberCount")) for cid, c in channel_map.items()}
    for c in channels:
        upsert_channel_record(conn, c, category or "discovered", active=active, notes=notes)

    rows = []
    for v in items:
        row = finalize_metrics(parse_video(v), subscriber_counts.get(v.get("snippet", {}).get("channelId")))
        transcript_payload = (transcripts_by_video or {}).get(row.get("video_id"))
        if transcript_payload:
            segments, transcript_error = transcript_payload
            row.setdefault("analysis", {})["transcript"] = (
                analyze_transcript(segments, row.get("duration_s")) if segments else
                {"available": False, "error": transcript_error}
            )
        thumbnail_payload = (thumbnails_by_video or {}).get(row.get("video_id"))
        if thumbnail_payload:
            row.setdefault("analysis", {})["thumbnail"] = thumbnail_payload.get("analysis")
            row.setdefault("analysis", {})["thumbnail_path"] = thumbnail_payload.get("path")
            row.setdefault("analysis", {})["thumbnail_url"] = thumbnail_payload.get("url")
        rows.append(row)
    by_channel = {}
    perf_by_channel = {}
    for row in rows:
        by_channel.setdefault(row.get("channel_id"), []).append(row.get("view_count") or 0)
        perf_by_channel.setdefault(row.get("channel_id"), []).append((row.get("metrics") or {}).get("viewsPerDay") or 0)
    medians = {cid: (statistics.median(vals) if vals else None) for cid, vals in by_channel.items()}
    perf_medians = {cid: (statistics.median(vals) if vals else None) for cid, vals in perf_by_channel.items()}

    observations = []
    for row in rows:
        median = perf_medians.get(row.get("channel_id"))
        row_perf = (row.get("metrics") or {}).get("viewsPerDay") or 0
        row["outperform_score"] = round(row_perf / median, 3) if median else None
        row["metrics"]["channelSampleMedianViews"] = medians.get(row.get("channel_id"))
        row["metrics"]["channelSampleMedianViewsPerDay"] = median
        row["metrics"]["outperformanceBasis"] = "views-per-day-vs-channel-sample-median"
        row["metrics"]["channelSampleSize"] = len(by_channel.get(row.get("channel_id"), []))
        row["fetched_at"] = intelligence_store.now()
        intelligence_store.upsert_competitor_video(conn, row)
        for obs in infer_observations(row, median, subscriber_counts.get(row.get("channel_id")), (comments_by_video or {}).get(row.get("video_id"), [])):
            intelligence_store.add_observation(conn, obs["observation_id"], obs["channel_id"], obs["video_id"],
                                               obs["observation_type"], obs["observation"], obs["evidence"], obs["confidence"])
            observations.append(obs)
    for obs in infer_thumbnail_pattern_observations(rows):
        intelligence_store.add_observation(conn, obs["observation_id"], obs["channel_id"], obs["video_id"],
                                           obs["observation_type"], obs["observation"], obs["evidence"], obs["confidence"])
        observations.append(obs)
    return rows, observations, channel_errors


def command_search(args):
    conn = learning_db.connect(args.db)
    payload, err = api_get("search", {
        "part": "snippet", "type": "video", "q": args.query, "maxResults": args.max_results,
        "order": "viewCount", "safeSearch": "none",
    })
    if payload is None:
        raise SystemExit(f"search failed: {err}")
    ids = [x.get("id", {}).get("videoId") for x in payload.get("items", []) if x.get("id", {}).get("videoId")]
    items, errors = video_details(ids)
    thumbnails_by_video = {}
    thumbnail_errors = {}
    if not args.no_thumbnails:
        thumbnails_by_video, thumbnail_errors = fetch_thumbnails(ids, len(ids))
    rows, observations, channel_errors = store_videos(conn, items, args.category, active=0,
                                                      notes=f"discovered from query: {args.query}",
                                                      thumbnails_by_video=thumbnails_by_video)
    conn.commit()
    summary = intelligence_store.export_state(conn)
    conn.close()
    out = {"query": args.query, "videos": len(rows), "channels": len({r.get('channel_id') for r in rows}),
           "observations": len(observations), "errors": errors | channel_errors | {"thumbnails": thumbnail_errors}, "export": summary}
    print(json.dumps(out, indent=2))


def command_add_channel(args):
    conn = learning_db.connect(args.db)
    item, err = resolve_channel(args.channel)
    if not item:
        raise SystemExit(f"channel resolution failed: {err}")
    row = upsert_channel_record(conn, item, args.category, active=1, notes=args.notes)
    conn.commit()
    intelligence_store.export_state(conn)
    conn.close()
    print(json.dumps(row, indent=2))


def fetch_transcripts(video_ids, max_videos=3):
    out = {}
    errors = {}
    for vid in list(video_ids)[:max_videos]:
        segments, err = fetch_transcript(vid)
        out[vid] = (segments, err)
        if err:
            errors[vid] = err
    return out, errors


def uploads_for_channel(item, max_videos):
    playlist = ((item.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not playlist:
        return [], "channel has no public uploads playlist"
    ids = []
    page = None
    while len(ids) < max_videos:
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": min(50, max_videos - len(ids))}
        if page:
            params["pageToken"] = page
        payload, err = api_get("playlistItems", params)
        if payload is None:
            return ids, err
        ids.extend((x.get("contentDetails") or {}).get("videoId") for x in payload.get("items", []))
        ids = [x for x in ids if x]
        page = payload.get("nextPageToken")
        if not page:
            break
    return ids[:max_videos], None


def fetch_comments(video_ids, max_comments):
    out = {}
    errors = {}
    for vid in video_ids:
        payload, err = api_get("commentThreads", {
            "part": "snippet", "videoId": vid, "maxResults": max_comments,
            "order": "relevance", "textFormat": "plainText",
        }, tries=2)
        if payload is None:
            errors[vid] = err
            if err and "insufficient authentication scopes" in err:
                errors["__remaining_videos__"] = "skipped: OAuth token lacks commentThreads permission"
                break
            continue
        texts = []
        for item in payload.get("items", []):
            top = ((item.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
            if top.get("textDisplay"):
                texts.append(top["textDisplay"])
        out[vid] = texts
    return out, errors


def command_analyze_channel(args):
    conn = learning_db.connect(args.db)
    item, err = resolve_channel(args.channel)
    if not item:
        raise SystemExit(f"channel resolution failed: {err}")
    upsert_channel_record(conn, item, args.category, active=1, notes=args.notes)
    ids, upload_err = uploads_for_channel(item, args.max_videos)
    items, errors = video_details(ids)
    comments_by_video = {}
    comment_errors = {}
    if args.comments:
        comments_by_video, comment_errors = fetch_comments(ids, args.max_comments)
    transcripts_by_video = {}
    transcript_errors = {}
    if args.transcripts:
        transcripts_by_video, transcript_errors = fetch_transcripts(ids, args.max_transcripts)
    thumbnails_by_video = {}
    thumbnail_errors = {}
    if not args.no_thumbnails:
        thumbnails_by_video, thumbnail_errors = fetch_thumbnails(ids, len(ids))
    rows, observations, channel_errors = store_videos(conn, items, args.category, active=1, notes=args.notes,
                                                      comments_by_video=comments_by_video,
                                                      transcripts_by_video=transcripts_by_video,
                                                      thumbnails_by_video=thumbnails_by_video)
    conn.commit()
    summary = intelligence_store.export_state(conn)
    conn.close()
    print(json.dumps({"channel": item.get("id"), "title": (item.get("snippet") or {}).get("title"),
                      "videos": len(rows), "observations": len(observations),
                      "errors": {"uploads": upload_err, "videos": errors, "channels": channel_errors, "comments": comment_errors,
                                   "transcripts": transcript_errors, "thumbnails": thumbnail_errors},
                      "export": summary}, indent=2))


def command_analyze_video(args):
    conn = learning_db.connect(args.db)
    items, errors = video_details([args.video_id])
    if not items:
        raise SystemExit(f"video lookup failed: {errors}")
    comments_by_video = {}
    if args.comments:
        comments_by_video, _ = fetch_comments([args.video_id], args.max_comments)
    transcripts_by_video = {}
    if args.transcripts:
        transcripts_by_video, _ = fetch_transcripts([args.video_id], 1)
    thumbnails_by_video = {}
    if not args.no_thumbnails:
        thumbnails_by_video, _ = fetch_thumbnails([args.video_id], 1)
    rows, observations, channel_errors = store_videos(conn, items, args.category, active=0,
                                                      notes="individual video analysis", comments_by_video=comments_by_video,
                                                      transcripts_by_video=transcripts_by_video,
                                                      thumbnails_by_video=thumbnails_by_video)
    conn.commit()
    intelligence_store.export_state(conn)
    conn.close()
    print(json.dumps({"video": rows[0], "observations": observations}, indent=2)[:6000])


def command_refresh(args):
    """Analyze every active monitored channel in the competitor database."""
    conn = learning_db.connect(args.db)
    channels = [dict(r) for r in conn.execute("SELECT * FROM competitors WHERE active=1 ORDER BY category,channel_title")]
    results = []
    for ch in channels:
        item, err = resolve_channel(ch["channel_id"])
        if not item:
            results.append({"channel_id": ch["channel_id"], "error": err})
            continue
        upsert_channel_record(conn, item, ch.get("category") or "uncategorized", active=1, notes=ch.get("notes"))
        ids, upload_err = uploads_for_channel(item, args.max_videos)
        items, errors = video_details(ids)
        comments_by_video = {}
        comment_errors = {}
        if args.comments:
            comments_by_video, comment_errors = fetch_comments(ids, args.max_comments)
        transcripts_by_video = {}
        transcript_errors = {}
        if args.transcripts:
            transcripts_by_video, transcript_errors = fetch_transcripts(ids, args.max_transcripts)
        thumbnails_by_video = {}
        thumbnail_errors = {}
        if not args.no_thumbnails:
            thumbnails_by_video, thumbnail_errors = fetch_thumbnails(ids, len(ids))
        rows, observations, channel_errors = store_videos(
            conn, items, ch.get("category") or "uncategorized", active=1,
            notes=ch.get("notes"), comments_by_video=comments_by_video,
            transcripts_by_video=transcripts_by_video,
            thumbnails_by_video=thumbnails_by_video,
        )
        conn.commit()
        results.append({"channel_id": ch["channel_id"], "channel_title": ch.get("channel_title"),
                        "videos": len(rows), "observations": len(observations),
                        "errors": {"uploads": upload_err, "videos": errors,
                                   "channels": channel_errors, "comments": comment_errors,
                                   "transcripts": transcript_errors, "thumbnails": thumbnail_errors}})
    summary = intelligence_store.export_state(conn)
    conn.close()
    print(json.dumps({"channels_refreshed": len(results), "results": results, "export": summary}, indent=2))


def command_report(args):
    conn = learning_db.connect(args.db)
    comps = intelligence_store.rows(conn, "SELECT * FROM competitors ORDER BY category,channel_title")
    vids = intelligence_store.rows(conn, "SELECT * FROM competitor_videos ORDER BY view_count DESC LIMIT 20")
    total_videos = conn.execute("SELECT COUNT(*) FROM competitor_videos").fetchone()[0]
    obs = intelligence_store.rows(conn, "SELECT observation_type,COUNT(*) n FROM competitor_observations GROUP BY observation_type ORDER BY n DESC")
    ideas = intelligence_store.rows(conn, "SELECT * FROM improvement_ideas WHERE status<>'evidence-stale' ORDER BY priority_score DESC LIMIT 10")
    stale_ideas = intelligence_store.rows(conn, "SELECT * FROM improvement_ideas WHERE status='evidence-stale' ORDER BY updated_at DESC LIMIT 10")
    report = {
        "generated_at": intelligence_store.now(),
        "competitors": comps,
        "video_count": total_videos,
        "top_videos": vids,
        "observation_counts": obs,
        "top_improvement_ideas": ideas,
        "evidence_stale_ideas": stale_ideas,
    }
    path = INTEL_ROOT / "reports" / f"competitive-intelligence-{report['generated_at'][:10]}.json"
    intelligence_store.dump_json(path, report)
    lines = [f"# Competitive intelligence report — {report['generated_at'][:10]}", "",
             f"Tracked channels: **{len(comps)}**; analyzed videos: **{total_videos}**", "",
             "Public metadata, transcripts, comments where authorized, and thumbnail signals are leads only. Competitor CTR/retention are private and must never be inferred as facts.", "",
             "## Monitored and candidate channels", ""]
    for ch in comps:
        state = "active" if ch.get("active") else "candidate/inactive"
        lines.append(f"- **{ch.get('channel_title')}** — `{ch.get('category')}`, {state}, {ch.get('subscriber_count') or 'unknown'} public subscribers")
    if not comps:
        lines.append("No channels tracked yet.")
    lines += ["", "## Raw stored observation counts", ""]
    lines += [f"- `{r['observation_type']}`: {r['n']}" for r in obs] or ["No observations yet."]
    lines += ["", "Raw observations are evaluator inputs, not validated ideas; weak, irrelevant or superseded observations are filtered during evaluation."]
    lines += ["", "## Strongest public-video signals in the stored sample", ""]
    learning_vids = []
    for v in vids:
        try:
            analysis = json.loads(v.get("analysis_json") or "{}")
        except Exception:
            analysis = {}
        relevant = analysis.get("learning_content_relevant")
        if relevant is None:
            relevant = analyze_metadata(v.get("title") or "", "", [], v.get("duration_s")).get("learning_content_relevant")
        if relevant:
            learning_vids.append(v)
    for v in learning_vids[:8]:
        metrics = json.loads(v.get("metrics_json") or "{}") if isinstance(v.get("metrics_json"), str) else (v.get("metrics") or {})
        lines.append(f"- `{v.get('video_id')}` {v.get('channel_title')}: “{(v.get('title') or '')[:90]}” — {v.get('view_count')} public views; views/day {metrics.get('viewsPerDay')}; age-normalized sample outperformance {v.get('outperform_score')}")
    if not learning_vids:
        lines.append("No learning-content videos analyzed yet.")
    lines += ["", "## Highest-priority improvement ideas", ""]
    for idea in ideas:
        lines.append(f"- **{idea['title']}** ({idea.get('status')}, priority {idea.get('priority_score')}): {idea.get('proposed_adaptation')}")
    if not ideas:
        lines.append("No evaluated ideas yet. Run tools/innovation_evaluator.py after collecting observations.")
    if stale_ideas:
        lines += ["", "## Evidence-stale ideas retained for audit", ""]
        for idea in stale_ideas:
            lines.append(f"- **{idea['title']}** — excluded from current production guidance because supporting evidence did not survive relevance/classifier review.")
    md = INTEL_ROOT / "reports" / f"competitive-intelligence-{report['generated_at'][:10]}.md"
    md.write_text("\n".join(lines) + "\n")
    conn.close()
    print("\n".join(lines))
    print("written:", md)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query"); s.add_argument("--category", default="discovered"); s.add_argument("--max-results", type=int, default=10)
    s.add_argument("--no-thumbnails", action="store_true")
    a = sub.add_parser("add-channel")
    a.add_argument("channel"); a.add_argument("--category", default="uncategorized"); a.add_argument("--notes")
    c = sub.add_parser("analyze-channel")
    c.add_argument("channel"); c.add_argument("--category", default="uncategorized"); c.add_argument("--max-videos", type=int, default=12)
    c.add_argument("--comments", action="store_true"); c.add_argument("--max-comments", type=int, default=20)
    c.add_argument("--transcripts", action="store_true"); c.add_argument("--max-transcripts", type=int, default=3)
    c.add_argument("--no-thumbnails", action="store_true"); c.add_argument("--notes")
    v = sub.add_parser("analyze-video")
    v.add_argument("video_id"); v.add_argument("--category", default="discovered"); v.add_argument("--comments", action="store_true"); v.add_argument("--max-comments", type=int, default=20)
    v.add_argument("--transcripts", action="store_true"); v.add_argument("--no-thumbnails", action="store_true")
    ref = sub.add_parser("refresh")
    ref.add_argument("--max-videos", type=int, default=8); ref.add_argument("--comments", action="store_true"); ref.add_argument("--max-comments", type=int, default=20)
    ref.add_argument("--transcripts", action="store_true"); ref.add_argument("--max-transcripts", type=int, default=3)
    ref.add_argument("--no-thumbnails", action="store_true")
    r = sub.add_parser("report")
    for p in (s, a, c, v, ref, r):
        p.add_argument("--db")
    args = ap.parse_args()
    intelligence_store.ensure_dirs()
    if args.cmd == "search":
        command_search(args)
    elif args.cmd == "add-channel":
        command_add_channel(args)
    elif args.cmd == "analyze-channel":
        command_analyze_channel(args)
    elif args.cmd == "analyze-video":
        command_analyze_video(args)
    elif args.cmd == "refresh":
        command_refresh(args)
    else:
        command_report(args)


if __name__ == "__main__":
    main()
