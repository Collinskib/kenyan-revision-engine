"""GSC demand-mining engine — pulls mwalimuease.com Search Console queries into
data/research.sqlite and classifies them by intent group, grade, subject and audience.

Credentials: service account configured in ~/.config/claude-seo/google-api.json
(outside the repo — never copy it in). Read-only scope.

Usage:
  python3 tools/gsc_mining.py pull [--days 90] [--rows 5000]
  python3 tools/gsc_mining.py classify
  python3 tools/gsc_mining.py report
"""
import argparse
import json
import re
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jwt
import requests

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "research.sqlite"
CONF = json.load(open(Path.home() / ".config" / "claude-seo" / "google-api.json"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS gsc_queries (
  query TEXT, period_start TEXT, period_end TEXT,
  clicks INTEGER, impressions INTEGER, ctr REAL, position REAL,
  PRIMARY KEY (query, period_start, period_end)
);
CREATE TABLE IF NOT EXISTS gsc_query_intel (
  query TEXT PRIMARY KEY,
  intent_json TEXT, grade TEXT, subject TEXT, audience TEXT,
  total_impressions INTEGER, total_clicks INTEGER, best_position REAL,
  first_seen TEXT, updated_at TEXT
);
"""

INTENT_GROUPS = {
    "question": ["how to", "what is", "why", "explain", "difference between", "calculate",
                 "identify", "meaning of", "define", "describe", "state"],
    "notes": ["notes", "revision notes", "summary", "study notes", "topic notes"],
    "downloads": ["pdf", "download", "printable", "worksheet", "past paper"],
    "assessment": ["questions and answers", "assessment", "revision questions", "kjsea",
                   "kpsea", "exams", "opener exam", "end term", "midterm", "mock"],
    "teacher_resources": ["schemes of work", "lesson plan", "lesson notes", "rubric",
                          "record of work", "teacher resources", "curriculum design"],
    "career": ["pathway", "career", "senior school", "placement", "selection"],
    "parent_guidance": ["report card", "grading", "performance level", "cbe points",
                        "assessment scores"],
}

SUBJECTS = ["mathematics", "maths", "english", "kiswahili", "science", "integrated science",
            "agriculture", "social studies", "cre", "ire", "hre", "pretechnical", "pre-technical",
            "computer science", "home science", "music", "art", "physical education", "french",
            "german", "mandarin", "arabic", "business studies", "geography", "history", "biology",
            "chemistry", "physics"]

GRADE_RE = re.compile(r"\bgrade[\s-]?(\d{1,2})\b|\bg[\s-]?(\d{1,2})\b", re.I)
TEACHER_TERMS = ["schemes of work", "lesson plan", "rubric", "record of work", "curriculum design",
                 "lesson notes", "teacher", "timetable"]
PARENT_TERMS = ["report card", "placement", "senior school", "pathway", "admission", "fees"]


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA busy_timeout=60000')
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def token(scopes):
    sa = json.load(open(Path(CONF["service_account_path"]).expanduser()))
    now = int(time.time())
    payload = {"iss": sa["client_email"], "sub": sa["client_email"], "aud": sa["token_uri"],
               "iat": now, "exp": now + 3600, "scope": " ".join(scopes)}
    signed = jwt.encode(payload, sa["private_key"], algorithm="RS256",
                        headers={"kid": sa.get("private_key_id")})
    r = requests.post(sa["token_uri"], data={
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": signed}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def pull(args):
    tok = token(["https://www.googleapis.com/auth/webmasters.readonly"])
    site = CONF["default_property"]
    url = ("https://www.googleapis.com/webmasters/v3/sites/"
           + requests.utils.quote(site, safe="") + "/searchAnalytics/query")
    end = date.today() - timedelta(days=3)
    start = end - timedelta(days=args.days)
    conn = connect()
    fetched = 0
    start_row = 0
    while True:
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(),
                "dimensions": ["query"], "rowLimit": min(args.rows, 25000),
                "startRow": start_row, "dataState": "all"}
        r = requests.post(url, headers={"Authorization": f"Bearer {tok}"}, json=body, timeout=60)
        if r.status_code != 200:
            print(f"[error] GSC HTTP {r.status_code}: {r.text[:300]}")
            break
        rows = r.json().get("rows", [])
        if not rows:
            break
        for row in rows:
            conn.execute(
                "INSERT OR REPLACE INTO gsc_queries (query, period_start, period_end, clicks, impressions, ctr, position)"
                " VALUES (?,?,?,?,?,?,?)",
                (row["keys"][0].lower(), start.isoformat(), end.isoformat(),
                 row["clicks"], row["impressions"], row["ctr"], row["position"]))
        fetched += len(rows)
        print(f"fetched {len(rows)} rows (total {fetched})")
        if len(rows) < min(args.rows, 25000):
            break
        start_row += len(rows)
        time.sleep(1)
    conn.commit()
    print(f"pull done: {fetched} queries for {start}..{end}")


def classify_query(q):
    q = q.lower()
    intents = [g for g, terms in INTENT_GROUPS.items() if any(t in q for t in terms)] or ["other"]
    m = GRADE_RE.search(q)
    grade = None
    if m:
        grade = f"grade{m.group(1) or m.group(2)}"
    elif "form" in q:
        fm = re.search(r"\bform[\s-]?(\d)\b", q)
        grade = f"form{fm.group(1)}" if fm else None
    subject = None
    for s in sorted(SUBJECTS, key=len, reverse=True):
        if s in q:
            subject = s
            break
    audience = "learner"
    if any(t in q for t in TEACHER_TERMS):
        audience = "teacher"
    elif any(t in q for t in PARENT_TERMS):
        audience = "parent"
    return intents, grade, subject, audience


def classify(args):
    conn = connect()
    rows = conn.execute(
        "SELECT query, SUM(impressions) imp, SUM(clicks) clk, MIN(position) pos"
        " FROM gsc_queries GROUP BY query").fetchall()
    stamp = datetime.now(timezone.utc).isoformat()
    for r in rows:
        intents, grade, subject, audience = classify_query(r["query"])
        existing = conn.execute("SELECT first_seen FROM gsc_query_intel WHERE query=?",
                                (r["query"],)).fetchone()
        first_seen = existing["first_seen"] if existing else stamp
        conn.execute(
            "INSERT OR REPLACE INTO gsc_query_intel (query, intent_json, grade, subject, audience,"
            " total_impressions, total_clicks, best_position, first_seen, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (r["query"], json.dumps(intents), grade, subject, audience,
             r["imp"], r["clk"], r["pos"], first_seen, stamp))
    conn.commit()
    print(f"classified {len(rows)} queries")


def report(args):
    conn = connect()
    print("== top queries by impressions ==")
    for r in conn.execute(
            "SELECT query, total_impressions imp, total_clicks clk, best_position pos, grade, subject, audience, intent_json"
            " FROM gsc_query_intel ORDER BY imp DESC LIMIT 40"):
        print(f"{r['imp']:>7} imp {r['clk']:>5} clk pos{r['pos']:>5.1f} [{r['audience'][:7]:>7}] {r['query'][:65]}")
    print("\n== high-impression low-CTR opportunities (>=100 imp, pos 5-30, ctr < 2%) ==")
    n = 0
    for r in conn.execute(
            "SELECT query, total_impressions imp, total_clicks clk, best_position pos, intent_json, grade, subject"
            " FROM gsc_query_intel WHERE imp >= 100 AND pos BETWEEN 5 AND 30"
            " AND CAST(clk AS REAL)/imp < 0.02 ORDER BY imp DESC LIMIT 40"):
        print(f"{r['imp']:>7} imp {r['clk']:>5} clk pos{r['pos']:>5.1f}  {r['query'][:65]}  {r['intent_json']}")
        n += 1
    print(f"\n{n} low-CTR opportunities")
    print("\n== demand by subject ==")
    for r in conn.execute(
            "SELECT COALESCE(subject,'(none)') s, SUM(total_impressions) imp, COUNT(*) n"
            " FROM gsc_query_intel GROUP BY s ORDER BY imp DESC LIMIT 15"):
        print(f"{r['imp']:>8} imp across {r['n']:>4} queries  {r['s']}")
    print("\n== demand by audience ==")
    for r in conn.execute(
            "SELECT audience a, SUM(total_impressions) imp, COUNT(*) n FROM gsc_query_intel GROUP BY a ORDER BY imp DESC"):
        print(f"{r['imp']:>8} imp across {r['n']:>4} queries  {r['a']}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pull")
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--rows", type=int, default=5000)
    sub.add_parser("classify")
    sub.add_parser("report")
    args = ap.parse_args()
    {"pull": pull, "classify": classify, "report": report}[args.cmd](args)


if __name__ == "__main__":
    main()
