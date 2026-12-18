"""Tests — stdlib unittest, no dependencies. Run: python -m unittest discover"""
import tempfile
import unittest
from pathlib import Path

from ats_checker.checks import (
    check_contact, check_formatting, check_keywords, check_quantified,
    extract_keywords,
)
from ats_checker.cli import score_resume
from ats_checker.parse import extract_text

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = (ROOT / "examples" / "sample-resume.txt").read_text()
JOB = (ROOT / "examples" / "sample-job.txt").read_text()

WEAK = """John Smith
Experience
- Responsible for various tasks
- Worked on stuff with the team
- Helped with projects
"""


class TestScoring(unittest.TestCase):
    def test_strong_resume_scores_high(self):
        report = score_resume(SAMPLE, JOB)
        self.assertGreaterEqual(report["score"], 80)

    def test_weak_resume_scores_low(self):
        report = score_resume(WEAK)
        self.assertLess(report["score"], 50)

    def test_job_match_beats_no_job(self):
        with_job = score_resume(SAMPLE, JOB)["score"]
        without = score_resume(SAMPLE)["score"]
        self.assertGreater(with_job, without)

    def test_score_within_bounds(self):
        for text in ("", SAMPLE, WEAK):
            s = score_resume(text)["score"]
            self.assertTrue(0 <= s <= 100)


class TestChecks(unittest.TestCase):
    def test_contact_found(self):
        r = check_contact(SAMPLE)
        self.assertEqual(r.score, r.max_score)

    def test_contact_missing(self):
        r = check_contact(WEAK)
        self.assertEqual(r.score, 0)
        self.assertTrue(r.fixes)

    def test_quantified_ratio(self):
        self.assertGreater(check_quantified(SAMPLE).score, 10)
        self.assertEqual(check_quantified(WEAK).score, 0)

    def test_keywords_missing_reported(self):
        r = check_keywords(SAMPLE, JOB)
        fixes = " ".join(r.fixes)
        self.assertIn("kafka", fixes.lower())

    def test_extract_keywords_finds_known_terms(self):
        kws = extract_keywords(JOB)
        self.assertIn("python", kws)
        self.assertIn("a/b testing", kws)

    def test_table_marker_penalised(self):
        clean = check_formatting(SAMPLE).score
        tabled = check_formatting(SAMPLE + "\n[ats-checker: table detected in docx]").score
        self.assertLess(tabled, clean)


class TestParsing(unittest.TestCase):
    def test_txt_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.txt"
            p.write_text(SAMPLE)
            self.assertEqual(extract_text(p), SAMPLE)

    def test_unsupported_type(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.png"
            p.write_bytes(b"\x89PNG")
            with self.assertRaises(ValueError):
                extract_text(p)


if __name__ == "__main__":
    unittest.main()
