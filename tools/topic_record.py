"""Topic record generator — the contract between research, script-generation and rendering.

Per the 2026-12-19 CBC-hub strategy: the intelligence engine decides WHAT to teach,
the creative engine decides HOW, and the production engine executes. The topic record
is the structured handoff — the script agent must not independently invent grade,
strand or learning objectives.

Six video formats (Remotion-compatible):
  A visual_explainer   — question -> visual mystery -> explanation -> demonstration -> recap
  B character_debate   — two characters disagree -> evidence -> explanation -> resolution
  C solve_with_me      — challenge -> thinking pause -> progressive solution -> exam tip
  D story_driven       — real-world scenario -> problem -> investigation -> lesson
  E pathway_guide      — common question -> explain choices -> examples -> next steps
  F teacher_parent_guide — problem -> what it means -> example -> practical takeaway

Usage:
  python3 tools/topic_record.py generate <topic-key>          # from topic_opportunities
  python3 tools/topic_record.py generate --top 5              # top N opportunities
  python3 tools/topic_record.py show <topic-key>
"""
import argparse
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "research.sqlite"
OUT = ROOT / "data" / "topic-records"

FORMATS = {
    "visual_explainer": {
        "beats": ["hook", "scenario", "first_explanation", "demonstration",
                  "prediction_question", "deeper_explanation", "kenyan_example",
                  "knowledge_check", "recap"],
        "best_for": "science, agriculture, mathematics concepts",
    },
    "character_debate": {
        "beats": ["disagreement", "evidence", "explanation", "resolution", "knowledge_check"],
        "best_for": "misconceptions, comparisons, social studies",
    },
    "solve_with_me": {
        "beats": ["challenge", "thinking_pause", "progressive_solution", "exam_tip", "recap"],
        "best_for": "mathematics, assessment questions",
    },
    "story_driven": {
        "beats": ["scenario", "problem", "investigation", "lesson", "knowledge_check", "recap"],
        "best_for": "agriculture, environment, geography, history",
    },
    "pathway_guide": {
        "beats": ["common_question", "explain_choices", "practical_examples", "next_steps"],
        "best_for": "career pathways, senior school guidance",
    },
    "teacher_parent_guide": {
        "beats": ["problem", "what_it_means", "example", "practical_takeaway"],
        "best_for": "CBC implementation, report cards, assessment guidance",
    },
}

MATH_TOKENS = {"fractions", "percentages", "area", "perimeter", "volume", "algebra",
               "decimals", "ratio", "proportion", "integers", "angles", "geometry", "measurement"}
VISUAL_SCIENCE_TOKENS = {"photosynthesis", "digestion", "respiration", "reproduction", "energy",
                         "force", "motion", "heat", "light", "sound", "electricity", "magnetism"}
STORY_TOKENS = {"soil", "erosion", "water", "weather", "climate", "environment", "pollution",
                "conservation", "crops", "livestock", "migration", "population", "rocks"}
DEBATE_TOKENS = {"types", "difference", "comparison", "versus", "vs", "sandy", "clay", "loam"}


def pick_format(topic, subject, audience):
    toks = set(re.findall(r"[a-z]+", topic.lower()))
    if audience in ("parent", "teacher"):
        if any(t in toks for t in ("pathway", "career", "placement", "senior", "selection")):
            return "pathway_guide"
        return "teacher_parent_guide"
    if subject in ("mathematics", "maths") or toks & MATH_TOKENS:
        return "solve_with_me"
    if toks & DEBATE_TOKENS:
        return "character_debate"
    if toks & STORY_TOKENS:
        return "story_driven"
    if toks & VISUAL_SCIENCE_TOKENS or subject in ("science", "integrated science"):
        return "visual_explainer"
    return "visual_explainer"


def load_opportunity(conn, topic_key):
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM topic_opportunities WHERE topic=?", (topic_key,)).fetchone()
    return dict(row) if row else None


def make_record(opp):
    evidence = json.loads(opp.get("evidence_json") or "{}")
    topic_display = " ".join(w.capitalize() for w in opp["topic"].split())
    fmt = pick_format(opp["topic"], opp.get("subject"), opp.get("audience"))
    grade = (opp.get("grade") or "").replace("grade", "Grade ").strip() or None
    record = {
        "topic": topic_display,
        "topic_key": opp["topic"],
        "grade": grade,
        "subject": (opp.get("subject") or "").title() or None,
        "strand": None,  # must be filled by curriculum research before scripting
        "sub_strand": None,
        "audience": (opp.get("audience") or "learner").capitalize(),
        "scores": {
            "search_demand": opp.get("gsc_score"),
            "youtube_outlier": opp.get("youtube_score"),
            "freshness": opp.get("freshness_score"),
            "curriculum": opp.get("curriculum_score"),
            "kenya": opp.get("kenya_score"),
            "production": opp.get("production_score"),
            "total_opportunity": opp.get("total_score"),
        },
        "decision": opp.get("decision"),
        "video_format": fmt,
        "format_beats": FORMATS[fmt]["beats"],
        "target_duration_seconds": 300 if fmt in ("visual_explainer", "story_driven") else 240,
        "learning_objectives": [],  # filled by curriculum research engine — never invented by scriptwriter
        "visual_requirements": [],
        "gsc_evidence": evidence.get("top_queries", []),
        "youtube_evidence": evidence.get("youtube_examples", []),
        "script_rules": {
            "one_central_objective": True,
            "no_welcome_back_openers": True,
            "required_elements": ["curiosity_opening", "concrete_example", "misconception",
                                  "visual_demonstration", "participation_moment",
                                  "knowledge_check", "concise_recap"],
        },
        "status": "needs_curriculum_research",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return record


def generate(args):
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    if args.topic_key:
        keys = [args.topic_key]
    else:
        rows = conn.execute(
            "SELECT topic FROM topic_opportunities ORDER BY total_score DESC LIMIT ?",
            (args.top,)).fetchall()
        keys = [r["topic"] for r in rows]
    OUT.mkdir(parents=True, exist_ok=True)
    made = []
    for key in keys:
        opp = load_opportunity(conn, key)
        if not opp:
            print(f"[warn] no opportunity row for {key!r} — run topic_opportunities.py build first")
            continue
        rec = make_record(opp)
        safe = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
        path = OUT / f"{safe}.json"
        path.write_text(json.dumps(rec, indent=2))
        made.append(path)
        print(f"{path.name}: format={rec['video_format']} score={rec['scores']['total_opportunity']} "
              f"grade={rec['grade']} subject={rec['subject']} audience={rec['audience']}")
    print(f"\nwrote {len(made)} topic records to {OUT}")


def show(args):
    safe = re.sub(r"[^a-z0-9]+", "-", args.topic_key.lower()).strip("-")
    path = OUT / f"{safe}.json"
    if not path.exists():
        print(f"no record at {path}")
        return
    print(path.read_text())


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("generate")
    p.add_argument("topic_key", nargs="?")
    p.add_argument("--top", type=int, default=5)
    p = sub.add_parser("show")
    p.add_argument("topic_key")
    args = ap.parse_args()
    {"generate": generate, "show": show}[args.cmd](args)


if __name__ == "__main__":
    main()
