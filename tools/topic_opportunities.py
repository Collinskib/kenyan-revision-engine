"""Topic opportunity engine — cross-references GSC demand with YouTube outlier
evidence and produces a ranked production queue.

Composite score (per the 2026-12-19 strategy):
  T = 0.25*GSC + 0.25*YouTube + 0.15*Freshness + 0.15*Curriculum + 0.10*Kenya + 0.10*Production

Decision bands: 80+ priority production, 65-79 queue, 50-64 research further, <50 defer.
GSC-strong+YouTube-weak = underserved opportunity (still valuable). Both weak = defer
unless curriculum importance justifies it.

Usage:
  python3 tools/topic_opportunities.py build
  python3 tools/topic_opportunities.py report [--min-score 50]
"""
import argparse
import json
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "research.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS topic_opportunities (
  topic TEXT PRIMARY KEY,
  grade TEXT, subject TEXT, audience TEXT,
  gsc_score REAL, youtube_score REAL, freshness_score REAL,
  curriculum_score REAL, kenya_score REAL, production_score REAL,
  total_score REAL, decision TEXT, evidence_json TEXT, built_at TEXT
);
"""

GENERIC_TOKENS = set("""
notes pdf download questions and answers revision assessment exam exams cbc cbe kenya kenyan
grade form junior secondary school primary how to what is the a an of in for with explained
explanation free new latest best top full complete paper papers test tests worksheet worksheets
term opener endterm end midterm mid kjsea kpsea knec nacada 2024 2025 2026 schemes work lesson
plans plan class video videos youtube part one two three all three
results result placement portal check checking online login log ac ke https www com site ministry
education kenya year use using way get howto number name search find latest today
your know child can will must student students parents parent should every really even much
more most many does did are was were been have has had not but all any each other when where
which who whom whose why how what does do if then than also just only very
""".split())

# Curriculum-anchor vocabulary: known CBC strand/concept terms boost curriculum confidence.
CURRICULUM_TERMS = set("""
soil erosion conservation photosynthesis fractions percentages area perimeter volume water cycle
food chain food web digestion respiration reproduction hygiene sanitation safety first aid
measurement geometry algebra decimals ratio proportion integers angles triangles plants animals
energy force motion heat light sound electricity magnetism weather climate rocks minerals
crops livestock poultry fishery pest disease weed planting germination nursery compost manure
democracy governance citizenship rights responsibilities migration urbanization population
map atlas compass direction latitude longitude environment pollution waste recycling
computer input output storage processing data programming keyboard typing
""".split())

# Topics that animate well (demonstrable processes/comparisons) are easier for the pipeline.
VISUAL_TERMS = set("""
soil erosion water cycle photosynthesis food chain digestion fractions percentages area
volume geometry angles plants animals energy force motion heat light sound electricity
weather climate rocks crops livestock germination compost pollution recycling map compass
""".split())


def connect():
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA busy_timeout=60000')
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def topic_tokens(text):
    toks = re.findall(r"[a-z]+", text.lower())
    return [t for t in toks if t not in GENERIC_TOKENS and len(t) > 2]


def build(args):
    conn = connect()
    # --- GSC side: cluster queries into topics ---
    qrows = conn.execute(
        "SELECT query, total_impressions imp, total_clicks clk, best_position pos, grade, subject, audience"
        " FROM gsc_query_intel").fetchall()
    topics = defaultdict(lambda: {"impressions": 0, "clicks": 0, "queries": [],
                                  "grades": defaultdict(int), "subjects": defaultdict(int),
                                  "audiences": defaultdict(int)})
    for r in qrows:
        toks = topic_tokens(r["query"])
        if not toks:
            continue
        key = " ".join(sorted(set(toks))[:4])
        if not key:
            continue
        t = topics[key]
        t["impressions"] += r["imp"] or 0
        t["clicks"] += r["clk"] or 0
        t["queries"].append({"q": r["query"], "imp": r["imp"]})
        if r["grade"]:
            t["grades"][r["grade"]] += r["imp"] or 0
        if r["subject"]:
            t["subjects"][r["subject"]] += r["imp"] or 0
        if r["audience"]:
            t["audiences"][r["audience"]] += r["imp"] or 0

    # --- YouTube side: match outlier videos to topics by token overlap ---
    vrows = conn.execute(
        "SELECT v.video_id, v.title, v.view_count, v.channel_follower_count, s.composite, s.adv"
        " FROM research_scores s JOIN research_videos v ON v.video_id = s.video_id").fetchall()
    vid_tokens = []
    for v in vrows:
        vid_tokens.append((v, set(topic_tokens(v["title"] or ""))))

    topic_keys = list(topics.keys())
    # normalization helpers
    max_imp = max((t["impressions"] for t in topics.values()), default=1) or 1
    max_yt = max((v["composite"] for v in vrows), default=100) or 100

    # drop noise: topics need at least 30 impressions to matter
    topic_keys = [k for k in topic_keys if topics[k]["impressions"] >= 30]
    conn.execute("DELETE FROM topic_opportunities")  # full rebuild — keys shift as clustering improves
    stamp = datetime.now(timezone.utc).isoformat()
    built = 0
    for key in topic_keys:
        t = topics[key]
        toks = set(key.split())
        # YouTube evidence: best-matching outlier videos
        matches = []
        for v, vt in vid_tokens:
            overlap = len(toks & vt)
            if overlap >= max(1, min(2, len(toks))):
                matches.append(v)
        yt_best = max((m["composite"] for m in matches), default=0)
        n_channels = len({m["video_id"] for m in matches})
        # normalized components 0-100
        g = min(100.0, 100.0 * (t["impressions"] / max_imp) ** 0.5)  # sqrt dampens runaway volume
        y = min(100.0, 100.0 * yt_best / max_yt) if matches else 0.0
        # freshness: clicks/impressions engagement as weak proxy until multi-period snapshots exist
        ctr = t["clicks"] / max(1, t["impressions"])
        f = min(100.0, ctr * 100 * 8)  # 12.5% CTR saturates — most queries far lower
        # curriculum importance: fraction of tokens that are curriculum-anchor terms
        n_anchor = len(toks & CURRICULUM_TERMS)
        c = min(100.0, 40.0 + 30.0 * n_anchor) if n_anchor else 25.0
        k = 100.0  # all GSC data here is kenyan-site traffic already; youtube-side kenya flag weighed in yt score
        n_visual = len(toks & VISUAL_TERMS)
        p = 80.0 if n_visual else 50.0
        total = 0.25 * g + 0.25 * y + 0.15 * f + 0.15 * c + 0.10 * k + 0.10 * p
        if g >= 50 and y >= 50:
            pass  # strongest tier, no adjustment
        elif g >= 50 and y < 30:
            total += 5  # underserved-opportunity bonus
        decision = ("priority" if total >= 80 else "queue" if total >= 65
                    else "research" if total >= 50 else "defer")
        grade = max(t["grades"], key=t["grades"].get) if t["grades"] else None
        subject = max(t["subjects"], key=t["subjects"].get) if t["subjects"] else None
        audience = max(t["audiences"], key=t["audiences"].get) if t["audiences"] else None
        top_queries = sorted(t["queries"], key=lambda x: -(x["imp"] or 0))[:5]
        evidence = {
            "top_queries": top_queries,
            "n_gsc_queries": len(t["queries"]),
            "n_youtube_matches": len(matches),
            "youtube_examples": [
                {"video_id": m["video_id"], "title": (m["title"] or "")[:80],
                 "views": m["view_count"], "outlier": round(m["composite"], 1)}
                for m in sorted(matches, key=lambda x: -x["composite"])[:3]],
        }
        conn.execute(
            "INSERT OR REPLACE INTO topic_opportunities (topic, grade, subject, audience,"
            " gsc_score, youtube_score, freshness_score, curriculum_score, kenya_score,"
            " production_score, total_score, decision, evidence_json, built_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (key, grade, subject, audience, round(g, 1), round(y, 1), round(f, 1),
             round(c, 1), round(k, 1), round(p, 1), round(total, 1), decision,
             json.dumps(evidence), stamp))
        built += 1
    conn.commit()
    print(f"built {built} topic opportunities")


def report(args):
    conn = connect()
    rows = conn.execute(
        "SELECT * FROM topic_opportunities WHERE total_score >= ? ORDER BY total_score DESC LIMIT ?",
        (args.min_score, args.limit)).fetchall()
    print(f"{'score':>5} {'G':>4} {'Y':>4} {'decision':>9}  topic")
    for r in rows:
        print(f"{r['total_score']:>5.0f} {r['gsc_score']:>4.0f} {r['youtube_score']:>4.0f} {r['decision']:>9}  "
              f"{r['topic'][:55]}  [{r['grade'] or '-'}|{r['subject'] or '-'}|{r['audience'] or '-'}]")
    out = ROOT / "data" / "research" / "topic-opportunities.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = []
    for r in rows:
        d = dict(r)
        d["evidence"] = json.loads(d.pop("evidence_json") or "{}")
        payload.append(d)
    out.write_text(json.dumps(payload, indent=2))
    print(f"\nwrote {out} ({len(rows)} topics >= {args.min_score})")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    p = sub.add_parser("report")
    p.add_argument("--min-score", type=float, default=50)
    p.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()
    args.limit = getattr(args, "limit", 40)
    {"build": build, "report": report}[args.cmd](args)


if __name__ == "__main__":
    main()
