# ATS Resume Checker

**Score your resume the way an applicant tracking system (ATS) reads it — locally, in seconds, with nothing uploaded.**

Most resumes are read by software before a human ever sees them. That software
parses your file top-to-bottom, looks for standard section headers, and
matches your words against the job posting's words. Tables, columns, missing
keywords, and vague bullets quietly sink otherwise strong candidates.

The usual fix is pasting your resume — phone number, email, work history and
all — into some random website that promises a score. This tool does the same
check on your own machine. Your resume never leaves it.

```text
$ ats-check resume.pdf --job posting.txt

ATS score: 97/100
Strong — likely to parse cleanly and match well.

✓ Contact info: 12/12
    Email found near the top.
    Phone number found near the top.
    LinkedIn / GitHub / website link found.
✓ Section headers: 14/14
    Sections detected: Experience, Education, Skills, Summary, Projects.
✓ Keyword coverage: 20.7/24
    Matched 19/22 keywords from the posting.
    → Missing keywords (add the ones you can honestly claim, using the
      posting's exact wording): machine learning, kafka, technical leadership
✓ Quantified impact: 14/14
    13/15 bullets contain a number (87%). Aim for 60%+.
...
Scored locally. Your resume never left this machine.
```

## Why

- **Private by design.** No uploads, no accounts, no tracking, no network
  calls at all. A resume is one of the most personal documents you own;
  checking it should not mean handing it to a stranger's server.
- **Actionable, not mysterious.** Every point lost comes with a specific fix,
  including the exact keywords from the posting that you are missing.
- **Honest scoring.** The rubric is in this README and in the source. No
  black box, no upsell, no "premium report".
- **Zero dependencies.** Pure Python 3.10+ standard library. One optional
  extra (`pypdf`) improves PDF extraction.

## Install

```bash
git clone https://github.com/Clark934/ats-resume-checker.git
cd ats-resume-checker
pip install .
```

Or run it without installing:

```bash
python -m ats_checker examples/sample-resume.txt --job examples/sample-job.txt
```

Optional, for the most reliable PDF text extraction:

```bash
pip install ".[pdf]"
```

## Usage

```bash
# Score a resume on its own
ats-check resume.pdf
ats-check resume.docx
ats-check resume.txt

# Score against a real job posting (recommended — this is the number
# that matters, because recruiters search by the posting's own words)
ats-check resume.pdf --job posting.txt

# Machine-readable output, for scripts and CI
ats-check resume.pdf --job posting.txt --json
```

Supported inputs: `.txt`, `.md`, `.docx`, `.pdf`.

- **.docx** is parsed with the standard library, including detection of
  tables (a common parsing hazard).
- **.pdf** uses `pypdf` if installed, otherwise a built-in extractor that
  handles most Word / Google Docs / LaTeX exports. If a PDF is image-based
  (a scan), extraction will come back nearly empty and the checker will
  tell you — export a text PDF instead.

## How scoring works

100 points across eight checks:

| Check | Points | What it looks for |
|---|---|---|
| Contact info | 12 | Email, phone, and a LinkedIn/GitHub link, near the top where parsers look first |
| Section headers | 14 | Standard headers: Experience, Education, Skills, plus Summary or Projects |
| Keyword coverage | 24 | Overlap with the job posting's keywords, using its exact wording |
| Quantified impact | 14 | Share of bullets containing a number (%, $, users, scale). 60%+ earns full marks |
| Action verbs | 10 | Bullets starting with led / built / shipped / cut, not "responsible for" |
| Formatting risks | 12 | Tables, multi-column layouts, decorative symbols, image-only PDFs |
| Length | 7 | Roughly 320–900 words (1–2 pages) |
| Dates | 7 | Recognisable date ranges on roles and degrees |

Without `--job`, keyword coverage is scored on breadth of recognised skill
terms and capped at 60% of its points — a real match needs the real posting.

A note on honesty: keyword stuffing fools no one and reads terribly to the
human who eventually opens your resume. The checker lists missing keywords
so you can add the ones you can truthfully claim, in the posting's wording.
Leave the rest out.

## Privacy

- Runs entirely on your machine. No network access, no telemetry.
- Reads only the files you pass it.
- The included `.gitignore` blocks committing real resumes by accident.

## Development

```bash
python -m unittest discover -v   # 12 tests, stdlib only
```

Project layout:

```text
ats_checker/
  parse.py    # txt/md/docx/pdf text extraction (stdlib first)
  checks.py   # the eight scoring checks and keyword extraction
  cli.py      # argument parsing, scoring, text/JSON output
examples/     # a sample resume + job posting (fictional person)
tests/        # unit tests
```

## Roadmap

- [ ] Section-by-section keyword placement (skills section vs. experience)
- [ ] Reading-order simulation for two-column PDFs
- [ ] More role vocabularies beyond software (data, product, design)
- [ ] `--fix` suggestions that rewrite weak bullet openers
- [ ] Publish to PyPI

Contributions welcome — especially new role vocabularies and real-world
parsing edge cases (with fictionalised examples, please).

## License

MIT. See [LICENSE](LICENSE).
