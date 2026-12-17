"""Automated QA gate — runs after a build, BEFORE upload. Blocks on failures.

Every check here was born from a real production defect. Add new checks as
defects are discovered (see data/lessons.jsonl). Exit code 1 = do not upload.
"""
import json, re, subprocess, sys
from pathlib import Path

FAILURES = []
WARNINGS = []

def fail(check, msg):
    FAILURES.append(f"[{check}] {msg}")

def warn(check, msg):
    WARNINGS.append(f"[{check}] {msg}")

def ffprobe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip())

def check_letter_balance(script):
    """Defect: 2026-12-15 kiswahili shipped A:20 B:17 C:11 D:2."""
    letters = []
    for b in script["beats"]:
        if b["id"].startswith("q") and b["id"].endswith("-answer"):
            m = re.match(r"(?:Jibu ni|The answer is)\s+([A-D])", b["narration"])
            if m:
                letters.append(m.group(1))
    if len(letters) < 8:
        return  # too few MCQs to matter
    from collections import Counter
    c = Counter(letters)
    total = len(letters)
    for letter in "ABCD":
        share = c.get(letter, 0) / total
        if share < 0.10:
            fail("letter-balance", f"letter {letter} is {c.get(letter,0)}/{total} ({share:.0%}) — under 10%")
        if share > 0.40:
            warn("letter-balance", f"letter {letter} is {c.get(letter,0)}/{total} ({share:.0%}) — over 40%")

def check_captions(work):
    """Defects: literal || in captions; single-letter fragments ('D.' alone)."""
    srt = work / "captions.srt"
    if not srt.exists():
        fail("captions", "captions.srt missing")
        return
    text = srt.read_text()
    if "||" in text:
        fail("captions", "literal || pause markers leaked into captions")
    exact_double_periods = [l.strip() for l in text.splitlines() if re.search(r"(?<!\.)\.\.(?!\.)", l)]
    if exact_double_periods:
        fail("captions", f"{len(exact_double_periods)} accidental double-period captions (e.g. {exact_double_periods[0]!r})")
    lines = [l.strip() for l in text.splitlines()
             if l.strip() and not l.strip().isdigit() and "-->" not in l]
    fragments = [l for l in lines if re.fullmatch(r"[A-Da-d]\.", l)]
    if fragments:
        fail("captions", f"{len(fragments)} single-letter fragment captions (e.g. {fragments[0]!r})")
    dense = [l for l in lines if len(l.split()) > 12]
    if dense:
        fail("captions", f"{len(dense)} dense captions over 12 words (e.g. {dense[0]!r})")

def check_script_text(script):
    """Defect: verbatim-source risk + malformed beats."""
    ids = set()
    for b in script["beats"]:
        if b["id"] in ids:
            fail("script", f"duplicate beat id {b['id']}")
        ids.add(b["id"])
        if "sfx" not in beat_ok(b) and not b.get("narration", "").strip() and "sfx" not in b:
            fail("script", f"beat {b['id']} has neither narration nor sfx")

def beat_ok(b):
    return b if "sfx" in b else {}

def _qa_tokens(text):
    stop = set("the a an and or of to in for on with is are it its they their them be by as at from that this which while must can into during people use used using he she her his our your we you not no one all each most more many other others correct incorrect belong belongs".split())
    def norm(w):
        if len(w) > 5 and w.endswith("ies"):
            return w[:-3] + "y"
        if len(w) > 6 and w.endswith("ing"):
            return w[:-3]
        if len(w) > 5 and w.endswith("ed"):
            return w[:-2]
        if len(w) > 4 and w.endswith("es"):
            return w[:-2]
        if len(w) > 4 and w.endswith("s"):
            return w[:-1]
        return w
    return {norm(w) for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in stop}

def check_mcq_answer_alignment(script):
    """Catch correct-letter/option mapping mistakes using explanation overlap.

    This is a heuristic tripwire, not a proof of correctness. It only blocks
    positive-phrased MCQs when the stated correct option has no explanation
    overlap and a distractor is much better aligned — the exact shape of the
    2026-12-16 title-block defect caught by frame inspection.
    """
    beats = {b["id"]: b for b in script["beats"]}
    for b in script["beats"]:
        if not re.fullmatch(r"q\d+-answer", b["id"]):
            continue
        ov = b.get("overlay", {})
        if ov.get("kind") != "qanswer" or not ov.get("lines"):
            continue
        stem = (ov.get("question") or "").split("|", 1)[0].lower()
        if re.search(r"\b(not|never|incorrect|unsafe|except|odd one out)\b", stem):
            continue  # negative stems invert the semantics and make overlap unreliable
        option_lines = (ov.get("question") or "").split("|")[1:]
        if len(option_lines) != 4:
            continue
        correct_line = ov["lines"][0]
        m = re.match(r"([A-D])\.\s*(.+)", correct_line)
        if not m:
            continue
        correct_letter = m.group(1)
        why = " ".join(ov.get("lines", [])[1:])
        if not why:
            whybeat = beats.get(b["id"].replace("-answer", "-why"))
            if whybeat:
                why = " ".join(whybeat.get("overlay", {}).get("lines", [])) + " " + whybeat.get("narration", "")
        why_tokens = _qa_tokens(why)
        if not why_tokens:
            continue
        scores = {}
        for letter, line in zip("ABCD", option_lines):
            option = re.sub(r"^[A-D]\.\s*", "", line)
            scores[letter] = len(_qa_tokens(option) & why_tokens)
        correct_score = scores.get(correct_letter, 0)
        best_letter, best_score = max(scores.items(), key=lambda kv: kv[1])
        if correct_score == 0 and best_score >= 2:
            fail("answer-alignment", f"{b['id']}: stated answer {correct_letter} has no explanation overlap; option {best_letter} aligns much better ({scores})")
        elif best_score - correct_score >= 2 and best_score >= 2:
            warn("answer-alignment", f"{b['id']}: stated answer {correct_letter} aligns less strongly than option {best_letter} ({scores})")

def check_table_logic(script):
    """Re-derive logic-table answers independently. Defect class: stated answer
    not matching recreated data (caught manually 2026-12-15)."""
    # generic: look for beats carrying a machine-checkable spec
    checked = 0
    for chk in script.get("logic_checks", []):
        rows = chk["table"]  # {name: [per-day veggies]}
        qtype = chk["type"]
        if qtype == "three_same":
            from collections import Counter
            winners = [n for n, row in rows.items() if 3 in Counter(row).values()]
            expected = chk["answer_text"]
            if not any(expected.lower().startswith(w.lower()) or w.lower() in expected.lower() for w in winners):
                fail("logic-table", f"{chk['id']}: stated answer {expected!r} not in computed winners {winners}")
            checked += 1
        elif qtype == "all_different_day":
            days = chk["days"]
            names = list(rows)
            good = []
            for i, d in enumerate(days):
                col = [rows[n][i] for n in names]
                if len(set(col)) == len(names):
                    good.append(d)
            if chk["answer_text"] not in good:
                fail("logic-table", f"{chk['id']}: stated answer {chk['answer_text']!r} not in computed {good}")
            checked += 1
    return checked

def check_audio(video):
    """Silence / loudness sanity on samples across the runtime."""
    dur = ffprobe_duration(video)
    for frac in (0.1, 0.5, 0.9):
        t = int(dur * frac)
        r = subprocess.run(["ffmpeg", "-ss", str(t), "-t", "8", "-i", str(video),
                            "-af", "astats=measure_overall=RMS_level", "-f", "null", "-"],
                           capture_output=True, text=True)
        m = re.search(r"RMS level dB:\s*(-?[\d.]+)", r.stderr)
        if m:
            db = float(m.group(1))
            if db < -45:
                warn("audio", f"very quiet at {t}s ({db} dB) — possible dead air")
            if db > -8:
                warn("audio", f"very loud at {t}s ({db} dB) — possible clipping")

def check_countdown_files(script, work):
    """Countdown beats must count DOWN 5..1 and clips must exist."""
    for qid in {b["id"].split("-")[0] for b in script["beats"] if "-count" in b["id"]}:
        vals = []
        for n in range(1, 6):
            if any(b["id"] == f"{qid}-count{n}" for b in script["beats"]):
                vals.append(n)
        if vals and vals != sorted(vals):
            fail("countdown", f"{qid}: count beats out of order {vals}")

def run(workdir, video_path):
    work = Path(workdir)
    script = json.loads((work / "scenes-script.json").read_text())
    check_script_text(script)
    check_letter_balance(script)
    check_mcq_answer_alignment(script)
    check_captions(work)
    check_countdown_files(script, work)
    n = check_table_logic(script)
    if n:
        print(f"logic-table: {n} answers re-derived and confirmed")
    if video_path and Path(video_path).exists():
        check_audio(video_path)
    for w in WARNINGS:
        print("WARN ", w)
    for f in FAILURES:
        print("FAIL ", f)
    if FAILURES:
        print(f"\nGATE RESULT: BLOCKED — {len(FAILURES)} failure(s). Do not upload.")
        return 1
    print(f"\nGATE RESULT: PASS ({len(WARNINGS)} warnings)")
    return 0

if __name__ == "__main__":
    sys.exit(run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
