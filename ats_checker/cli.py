"""Command-line interface.

Usage:
    ats-check resume.pdf
    ats-check resume.docx --job posting.txt
    python -m ats_checker resume.txt --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .checks import (
    check_action_verbs, check_contact, check_dates, check_formatting,
    check_keywords, check_length, check_quantified, check_sections,
)
from .parse import extract_text


def score_resume(text: str, job_text: str | None = None) -> dict:
    results = [
        check_contact(text),
        check_sections(text),
        check_keywords(text, job_text),
        check_quantified(text),
        check_action_verbs(text),
        check_formatting(text),
        check_length(text),
        check_dates(text),
    ]
    total = round(sum(r.score for r in results))
    total = max(0, min(100, total))
    if total >= 85:
        verdict = "Strong — likely to parse cleanly and match well."
    elif total >= 70:
        verdict = "Decent — a few fixes below will help."
    elif total >= 50:
        verdict = "At risk — several issues could hurt parsing or matching."
    else:
        verdict = "Needs work — start with the fixes below, top to bottom."
    return {
        "score": total,
        "verdict": verdict,
        "checks": [
            {
                "name": r.name,
                "score": round(r.score, 1),
                "max_score": r.max_score,
                "findings": r.findings,
                "fixes": r.fixes,
            }
            for r in results
        ],
    }


def render_text(report: dict) -> str:
    lines = [
        "",
        f"ATS score: {report['score']}/100",
        report["verdict"],
        "",
    ]
    for c in report["checks"]:
        mark = "✓" if c["score"] >= 0.8 * c["max_score"] else "✗"
        lines.append(f"{mark} {c['name']}: {c['score']:g}/{c['max_score']:g}")
        for f in c["findings"]:
            lines.append(f"    {f}")
        for fix in c["fixes"]:
            lines.append(f"    → {fix}")
    lines.append("")
    lines.append("Scored locally. Your resume never left this machine.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ats-check",
        description="Score a resume the way an ATS reads it. Local only, nothing uploaded.",
    )
    parser.add_argument("resume", help="Resume file (.txt, .md, .docx, .pdf)")
    parser.add_argument("--job", help="Job description file (.txt/.md) to match keywords against")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of text")
    parser.add_argument("--version", action="version", version=f"ats-check {__version__}")
    args = parser.parse_args(argv)

    try:
        text = extract_text(args.resume)
        job_text = Path(args.job).read_text(encoding="utf-8", errors="replace") if args.job else None
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = score_resume(text, job_text)
    print(json.dumps(report, indent=2) if args.json else render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
