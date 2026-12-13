from __future__ import annotations

import argparse
import json
from pathlib import Path

from .db import connect, record_artifact, record_paper, record_qc, record_question, sha256_file
from .ingest import convert_docx_to_pdf, ingest_pdf
from .kaggle_export import export_kaggle_payload
from .metadata import write_metadata
from .qc import validate_sample
from .scriptwriter import build_script
from .segment import write_segmentation_report
from .slides import make_slides
from .tts import synthesize_sections
from .video import build_video
from .agents.orchestrator import produce as agent_produce

ROOT = Path(__file__).resolve().parents[2]


def load_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def load_answers(paper_id: str) -> dict:
    path = ROOT / "data" / "answers" / f"{paper_id}.json"
    if not path.exists() and paper_id == "synthetic-paper":
        path = ROOT / "tests" / "fixtures" / "synthetic_answer_key.json"
    return json.loads(path.read_text(encoding="utf-8"))


def ingest_command() -> dict:
    cfg = load_config()
    docx = ROOT / cfg["source_docx"]
    pdf = convert_docx_to_pdf(docx, ROOT / "source_assets")
    manifest = ingest_pdf(pdf, ROOT / "data" / "extracted", ROOT / "output" / "page_previews")
    return {"pdf": str(pdf), "pages": manifest["page_count"]}


def segment_command() -> dict:
    cfg = load_config()
    report = write_segmentation_report(
        ROOT / cfg["source_pdf"], cfg["paper_id"], ROOT / "data" / "question_crops", ROOT / "data" / "qc"
    )
    return {"detected_count": report["detected_count"], "crops": list(report["crops"])}


def build_sample_command(question_id: str = "q001") -> dict:
    cfg = load_config()
    ingest_command()
    segment_command()
    answers = load_answers(cfg["paper_id"])
    answer = answers["questions"][question_id]
    sections = build_script(question_id, answer)
    script_dir = ROOT / "data" / "scripts"
    script_dir.mkdir(parents=True, exist_ok=True)
    (script_dir / f"{question_id}.json").write_text(json.dumps(sections, indent=2), encoding="utf-8")
    crop_path = ROOT / "data" / "question_crops" / f"{question_id}-part1.png"
    audio_paths = synthesize_sections(sections, cfg["voice"], cfg["fallback_voice"], ROOT / "data" / "audio" / question_id, cfg.get("tts_rate", "+0%"))
    slide_paths = make_slides(sections, crop_path, ROOT / "data" / "slides" / question_id)
    video_info = build_video(
        sections,
        audio_paths,
        slide_paths,
        ROOT / "data" / "video_sections" / question_id,
        ROOT / "data" / "final" / f"{question_id}-grade7-agriculture-revision.mp4",
        cfg["video"]["width"],
        cfg["video"]["height"],
        cfg["video"]["fps"],
    )
    metadata = write_metadata(question_id, answer, crop_path, ROOT / "data" / "metadata")
    qc = validate_sample(crop_path, audio_paths, Path(video_info["video"]), Path(video_info["srt"]), ROOT / "data" / "qc", sections)
    conn = connect(ROOT / "data" / "production.sqlite")
    record_paper(conn, cfg["paper_id"], sha256_file(ROOT / cfg["source_pdf"]))
    record_question(conn, cfg["paper_id"], question_id, answer.get("question_number", 0), "rendered")
    record_artifact(conn, cfg["paper_id"], question_id, "question_crop", crop_path)
    for path in audio_paths:
        record_artifact(conn, cfg["paper_id"], question_id, "audio_section", path)
    for path in slide_paths:
        record_artifact(conn, cfg["paper_id"], question_id, "slide", path)
    record_artifact(conn, cfg["paper_id"], question_id, "video", Path(video_info["video"]))
    record_artifact(conn, cfg["paper_id"], question_id, "captions", Path(video_info["srt"]))
    record_artifact(conn, cfg["paper_id"], question_id, "thumbnail", Path(metadata["thumbnail"]))
    record_qc(conn, cfg["paper_id"], question_id, ROOT / "data" / "qc" / "sample-qc-report.json", qc["overall_passed"])
    conn.close()
    return {"question_id": question_id, "video": video_info, "metadata": metadata, "qc": qc}



def produce_command(question_id: str = "q001") -> dict:
    """Agent-driven production: script -> critic -> edit -> voice -> video -> review -> final."""
    cfg = load_config()
    ingest_command()
    segment_command()
    answers = load_answers(cfg["paper_id"])
    answer = answers["questions"][question_id]
    crop_path = ROOT / "data" / "question_crops" / f"{question_id}-part1.png"
    report = agent_produce(question_id, answer, crop_path, cfg, ROOT)
    metadata = write_metadata(question_id, answer, crop_path, ROOT / "data" / "metadata")
    conn = connect(ROOT / "data" / "production.sqlite")
    record_paper(conn, cfg["paper_id"], sha256_file(ROOT / cfg["source_pdf"]))
    status = "rendered" if report["verdict"] == "approved_for_human_review" else "needs_attention"
    record_question(conn, cfg["paper_id"], question_id, answer.get("question_number", 0), status)
    record_artifact(conn, cfg["paper_id"], question_id, "video", Path(report["video"]["video"]))
    record_artifact(conn, cfg["paper_id"], question_id, "captions", Path(report["video"]["srt"]))
    record_artifact(conn, cfg["paper_id"], question_id, "thumbnail", Path(metadata["thumbnail"]))
    conn.close()
    report["metadata"] = metadata
    return report


def export_kaggle_command() -> dict:
    cfg = load_config()
    ingest_command()
    segment_command()
    return export_kaggle_payload(cfg["paper_id"], ROOT / "data" / "qc", ROOT / "data" / "extracted", ROOT / "data" / "kaggle_export")


def validate_command() -> dict:
    compileall = __import__("compileall")
    ok = compileall.compile_dir(str(ROOT / "src"), quiet=1)
    cfg = load_config()
    answer_path = ROOT / "data" / "answers" / f"{cfg['paper_id']}.json"
    answers = load_answers(cfg["paper_id"]) if answer_path.exists() else load_answers("synthetic-paper")
    required = {"question", "options", "correct_answer", "explanation", "steps", "exam_tip"}
    missing = []
    for qid, answer in answers["questions"].items():
        absent = required - set(answer)
        if absent:
            missing.append({"question_id": qid, "missing": sorted(absent)})
    result = {"python_compile_ok": bool(ok), "answer_schema_errors": missing, "answer_source": "local" if answer_path.exists() else "synthetic-fixture", "passed": bool(ok) and not missing}
    print(json.dumps(result, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(prog="revision-engine")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest")
    sub.add_parser("segment")
    sample = sub.add_parser("build-sample")
    sample.add_argument("--question", default="q001")
    produce = sub.add_parser("produce")
    produce.add_argument("--question", default="q001")
    sub.add_parser("export-kaggle")
    sub.add_parser("validate")
    args = parser.parse_args()
    if args.command == "ingest":
        print(json.dumps(ingest_command(), indent=2))
    elif args.command == "segment":
        print(json.dumps(segment_command(), indent=2))
    elif args.command == "build-sample":
        print(json.dumps(build_sample_command(args.question), indent=2))
    elif args.command == "produce":
        print(json.dumps(produce_command(args.question), indent=2))
    elif args.command == "export-kaggle":
        print(json.dumps(export_kaggle_command(), indent=2))
    elif args.command == "validate":
        result = validate_command()
        raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
