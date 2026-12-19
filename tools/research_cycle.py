"""Weekly research cycle — chains the intelligence pipeline end to end.

Cadence per the 2026-12-19 strategy:
  - search core queries: weekly
  - enrich newly discovered videos: daily
  - refresh promising stats (snapshots): every 3 days
  - transcripts of top outliers: weekly
  - rebuild topic opportunities + records: weekly

Usage:
  python3 tools/research_cycle.py [--skip-discover] [--quick]
"""
import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / ".venv" / "bin" / "python") if (ROOT / ".venv" / "bin" / "python").exists() else sys.executable


def step(cmd, name):
    print(f"\n=== {name} ===", flush=True)
    t0 = time.time()
    proc = subprocess.run([PY] + cmd, cwd=ROOT)
    print(f"--- {name} finished in {time.time()-t0:.0f}s (rc={proc.returncode})", flush=True)
    return proc.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-discover", action="store_true")
    ap.add_argument("--quick", action="store_true", help="smaller batches for a fast run")
    args = ap.parse_args()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    print(f"research cycle {stamp}")

    if not args.skip_discover:
        step(["tools/outlier_research.py", "discover",
              "--max-per-query", "10" if args.quick else "25"], "discover")
    step(["tools/outlier_research.py", "enrich",
          "--limit", "20" if args.quick else "80"], "enrich")
    step(["tools/outlier_research.py", "score"], "score")
    step(["tools/outlier_research.py", "transcripts",
          "--top", "5" if args.quick else "15"], "transcripts")
    step(["tools/gsc_mining.py", "pull"], "gsc-pull")
    step(["tools/gsc_mining.py", "classify"], "gsc-classify")
    step(["tools/topic_opportunities.py", "build"], "opportunities-build")
    step(["tools/topic_opportunities.py", "report"], "opportunities-report")
    step(["tools/outlier_research.py", "report"], "outlier-report")
    print("\ncycle complete")


if __name__ == "__main__":
    main()
