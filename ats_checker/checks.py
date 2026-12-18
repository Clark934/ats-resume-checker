"""Scoring checks. Each check returns a CheckResult; weights sum to 100.

Design notes (from real ATS behaviour):
- Parsers read top-to-bottom, left-to-right. Tables, text boxes, headers/
  footers and multi-column layouts scramble reading order.
- Recruiters search by exact keywords, so matching the job description's
  own wording matters more than synonyms.
- Numbers survive parsing and prove impact; vague bullets do not.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# ---------------------------------------------------------------- data types

@dataclass
class CheckResult:
    name: str
    score: float          # points earned
    max_score: float      # points possible
    findings: list[str] = field(default_factory=list)   # what we saw
    fixes: list[str] = field(default_factory=list)      # what to do

    @property
    def passed(self) -> bool:
        return self.score >= 0.8 * self.max_score


# ---------------------------------------------------------------- vocab

SECTION_PATTERNS: dict[str, list[str]] = {
    "Experience": [r"experience", r"work history", r"employment"],
    "Education": [r"education", r"academic background"],
    "Skills": [r"skills", r"technical skills", r"core competencies", r"technologies"],
    "Summary": [r"summary", r"profile", r"objective", r"about"],
    "Projects": [r"projects", r"selected projects"],
}

ACTION_VERBS = {
    "achieved", "architected", "automated", "built", "created", "cut",
    "delivered", "designed", "developed", "drove", "engineered", "grew",
    "implemented", "improved", "increased", "launched", "led", "managed",
    "migrated", "optimized", "owned", "reduced", "refactored", "scaled",
    "shipped", "spearheaded", "streamlined", "mentored", "founded",
    "introduced", "negotiated", "partnered", "presented", "published",
    "resolved", "saved", "trained", "won",
}

WEAK_OPENERS = [
    "responsible for", "worked on", "helped with", "assisted with",
    "duties included", "tasked with", "involved in",
]

STOPWORDS = {
    "the", "and", "for", "with", "you", "your", "our", "are", "will",
    "this", "that", "from", "have", "has", "who", "can", "all", "any",
    "job", "work", "team", "role", "years", "year", "experience",
    "including", "using", "use", "used", "ability", "strong", "skills",
    "etc", "per", "into", "across", "within", "about", "their", "they",
    "them", "then", "than", "more", "most", "other", "such", "also",
    "well", "must", "should", "would", "what", "when", "where", "how",
    "not", "but", "one", "two", "new", "day", "way", "get", "make",
    "looking", "required", "plus", "familiarity", "build", "building",
    "own", "senior", "engineer", "software", "products", "product",
    "services", "service", "design", "develop", "development", "run",
}

# Common tech / role terms worth matching exactly (multi-word first).
KNOWN_TERMS = [
    "machine learning", "deep learning", "data analysis", "a/b testing",
    "ci/cd", "rest api", "rest apis", "graphql", "typescript", "javascript",
    "python", "java", "golang", "rust", "react", "angular", "vue",
    "node.js", "sql", "postgresql", "mysql", "mongodb", "redis", "aws",
    "gcp", "azure", "kubernetes", "docker", "terraform", "git", "linux",
    "llm", "prompt engineering", "ai agents", "rag", "pytorch",
    "tensorflow", "pandas", "spark", "kafka", "airflow", "tableau",
    "excel", "product management", "project management", "agile", "scrum",
    "stakeholder management", "technical leadership", "system design",
    "distributed systems", "microservices", "api", "apis", "testing",
    "automated testing", "code review", "experimentation", "analytics",
    "statistics", "nlp", "computer vision",
]

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(\+?\d[\d\s().-]{7,}\d)")
LINK_RE = re.compile(r"(linkedin\.com|github\.com|https?://|www\.)", re.I)
DATE_RE = re.compile(
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}\b"
    r"|\b\d{1,2}/\d{4}\b"
    r"|\b(?:19|20)\d{2}\s*[-–—]\s*(?:(?:19|20)\d{2}|present|current)\b",
    re.I,
)
BULLET_RE = re.compile(r"^\s*(?:[-*•·▪◦]|\d+[.)])\s+(.*)$")
NUMBER_RE = re.compile(r"(\d[\d,.]*\s*(?:%|x\b|k\b|m\b|million|billion|users|customers|"
                       r"requests|seconds|minutes|hours|days|weeks|months|engineers|"
                       r"people|teams|projects|pipelines|devices|dollars|\$)?"
                       r"|\$\s?\d[\d,.]*[kmb]?)", re.I)


def _lines(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.splitlines()]


def _bullets(text: str) -> list[str]:
    out = []
    for ln in _lines(text):
        m = BULLET_RE.match(ln)
        if m and len(m.group(1).split()) >= 3:
            out.append(m.group(1).strip())
    return out


# ---------------------------------------------------------------- checks

def check_contact(text: str, max_score: float = 12) -> CheckResult:
    r = CheckResult("Contact info", 0, max_score)
    head = "\n".join(_lines(text)[:15])
    if EMAIL_RE.search(head):
        r.score += 5; r.findings.append("Email found near the top.")
    elif EMAIL_RE.search(text):
        r.score += 3; r.findings.append("Email found, but not near the top.")
        r.fixes.append("Move your email into the first few lines — parsers look there first.")
    else:
        r.fixes.append("Add an email address at the top. Without it, recruiters cannot reach you.")
    if PHONE_RE.search(head):
        r.score += 4; r.findings.append("Phone number found near the top.")
    else:
        r.fixes.append("Add a phone number at the top (plain text, not in a header/footer).")
    if LINK_RE.search(text):
        r.score += 3; r.findings.append("LinkedIn / GitHub / website link found.")
    else:
        r.fixes.append("Add a LinkedIn or GitHub URL as plain text.")
    r.score = min(r.score, max_score)
    return r


def check_sections(text: str, max_score: float = 14) -> CheckResult:
    r = CheckResult("Section headers", 0, max_score)
    found = []
    for name, pats in SECTION_PATTERNS.items():
        for ln in _lines(text):
            stripped = ln.strip().strip("#:").strip()
            if len(stripped) > 40:
                continue
            if any(re.fullmatch(p, stripped, re.I) or
                   re.match(p + r"\b", stripped, re.I) for p in pats):
                found.append(name)
                break
    core = ["Experience", "Education", "Skills"]
    for name in core:
        if name in found:
            r.score += 4
        else:
            r.fixes.append(f'Add a clearly labelled "{name}" section — parsers key on standard headers.')
    if "Summary" in found or "Projects" in found:
        r.score += 2
    else:
        r.fixes.append('Consider a short "Summary" or "Projects" section.')
    if found:
        r.findings.append("Sections detected: " + ", ".join(found) + ".")
    r.score = min(r.score, max_score)
    return r


def extract_keywords(job_text: str, top_n: int = 25) -> list[str]:
    low = job_text.lower()
    terms: list[str] = []
    for term in KNOWN_TERMS:
        if term in low:
            terms.append(term)
    words = [w.strip(".-") for w in re.findall(r"[a-z][a-z+#.-]{2,}", low)]
    counts = Counter(w for w in words
                     if w not in STOPWORDS and len(w) > 2 and w not in terms)
    for word, _ in counts.most_common(top_n):
        if word not in terms and not any(word in t.split() for t in terms):
            terms.append(word)
    return terms[:top_n]


def check_keywords(text: str, job_text: str | None, max_score: float = 24) -> CheckResult:
    r = CheckResult("Keyword coverage", 0, max_score)
    low = text.lower()
    if not job_text:
        # No JD: score on breadth of recognised terms, capped — a real
        # match needs the actual posting.
        present = [t for t in KNOWN_TERMS if t in low]
        r.score = min(max_score * 0.6, len(present) * 1.2)
        r.findings.append(f"No job description given; {len(present)} recognised skill terms found.")
        r.fixes.append("Re-run with --job <posting.txt> to score against the real posting. "
                       "That is the number that matters.")
        return r
    keywords = extract_keywords(job_text)
    if not keywords:
        r.findings.append("No keywords could be extracted from the job description.")
        return r
    hit = [k for k in keywords if k in low]
    miss = [k for k in keywords if k not in low]
    r.score = max_score * len(hit) / len(keywords)
    r.findings.append(f"Matched {len(hit)}/{len(keywords)} keywords from the posting.")
    if miss:
        r.fixes.append("Missing keywords (add the ones you can honestly claim, "
                       "using the posting's exact wording): " + ", ".join(miss[:12]) + ".")
    return r


def check_quantified(text: str, max_score: float = 14) -> CheckResult:
    r = CheckResult("Quantified impact", 0, max_score)
    bullets = _bullets(text)
    if not bullets:
        r.fixes.append("Use bullet points for achievements — parsers and recruiters scan bullets.")
        return r
    quantified = [b for b in bullets if NUMBER_RE.search(b)]
    ratio = len(quantified) / len(bullets)
    r.score = max_score * min(1.0, ratio / 0.6)  # 60% quantified = full marks
    r.findings.append(f"{len(quantified)}/{len(bullets)} bullets contain a number "
                      f"({ratio:.0%}). Aim for 60%+.")
    if ratio < 0.6:
        r.fixes.append("Add numbers to more bullets: %, $, users, time saved, team size, scale.")
    return r


def check_action_verbs(text: str, max_score: float = 10) -> CheckResult:
    r = CheckResult("Action verbs", 0, max_score)
    bullets = _bullets(text)
    if not bullets:
        r.fixes.append("No bullets found to check for action verbs.")
        return r
    strong = 0
    weak = []
    for b in bullets:
        low = b.lower()
        first = re.split(r"\W+", low)[0] if low else ""
        if first in ACTION_VERBS:
            strong += 1
        if any(low.startswith(w) for w in WEAK_OPENERS):
            weak.append(b[:60])
    ratio = strong / len(bullets)
    r.score = max_score * min(1.0, ratio / 0.7)
    r.findings.append(f"{strong}/{len(bullets)} bullets start with a strong action verb.")
    if weak:
        r.fixes.append('Replace weak openers ("responsible for", "worked on") with verbs '
                       "like led, built, shipped, cut.")
    elif ratio < 0.7:
        r.fixes.append("Start more bullets with a strong verb: led, built, launched, reduced.")
    return r


def check_formatting(text: str, max_score: float = 12) -> CheckResult:
    r = CheckResult("Formatting risks", max_score, max_score)
    if "[ats-checker: table detected" in text:
        r.score -= 5
        r.fixes.append("Your .docx contains a table. Many parsers scramble table cells — "
                       "use plain lines instead.")
    pipes = sum(1 for ln in _lines(text) if ln.count("|") >= 2)
    if pipes >= 3:
        r.score -= 4
        r.fixes.append("Looks like a table / multi-column layout (many '|' rows). "
                       "Single-column plain text parses most reliably.")
    tabs = sum(1 for ln in _lines(text) if "\t" in ln)
    if tabs >= 5:
        r.score -= 2
        r.fixes.append("Heavy tab use can signal columns. Prefer spaces and one column.")
    if "—" in text or "–" in text:
        # Not a parse failure, but some older systems mangle them.
        r.findings.append("Em/en dashes present — fine for modern ATS, plain hyphens are safest.")
    weird = len(re.findall(r"[★☆✓✔●■◆►]", text))
    if weird:
        r.score -= 2
        r.fixes.append("Decorative symbols/icons found. Some parsers drop or garble them; "
                       "use plain '-' bullets.")
    if len(text.strip()) < 200:
        r.score -= 6
        r.fixes.append("Very little text extracted. If this is a PDF, it may be image-based — "
                       "export a text PDF instead.")
    r.score = max(0.0, r.score)
    if not r.fixes:
        r.findings.append("No major formatting risks detected.")
    return r


def check_length(text: str, max_score: float = 7) -> CheckResult:
    r = CheckResult("Length", 0, max_score)
    words = len(text.split())
    r.findings.append(f"About {words} words.")
    if 320 <= words <= 900:
        r.score = max_score
        r.findings.append("In the sweet spot for 1-2 pages.")
    elif 220 <= words < 320 or 900 < words <= 1200:
        r.score = max_score * 0.7
        r.fixes.append("Slightly short/long. Most roles: 1 page early career, 2 pages senior.")
    elif words < 220:
        r.score = max_score * 0.3
        r.fixes.append("Too short — add achievements, skills, and project detail.")
    else:
        r.score = max_score * 0.3
        r.fixes.append("Too long — trim to the most relevant 1-2 pages for this role.")
    return r


def check_dates(text: str, max_score: float = 7) -> CheckResult:
    r = CheckResult("Dates", 0, max_score)
    dates = DATE_RE.findall(text)
    # findall with groups returns tuples; count non-empty matches instead
    count = len(DATE_RE.findall(text)) if dates else 0
    count = len([m for m in DATE_RE.finditer(text)])
    if count >= 3:
        r.score = max_score
        r.findings.append(f"{count} date ranges found.")
    elif count >= 1:
        r.score = max_score * 0.6
        r.fixes.append("Add start/end dates (Mon YYYY) to every role and degree.")
    else:
        r.fixes.append("No recognisable dates. Use 'Jan 2022 - Present' style on every role.")
    years = [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", text)]
    if years and max(years) > 2035:
        r.score = max(0.0, r.score - 2)
        r.fixes.append("A year far in the future appears — check for typos.")
    return r


ALL_CHECKS = [
    check_contact, check_sections, check_keywords, check_quantified,
    check_action_verbs, check_formatting, check_length, check_dates,
]
