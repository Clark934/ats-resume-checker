"""Extract plain text from .txt / .md / .docx / .pdf with stdlib only.

PDF support is best-effort: if `pypdf` is installed it is used; otherwise a
small fallback pulls text out of uncompressed / FlateDecode content streams.
That fallback covers most resumes exported from Word / Google Docs / LaTeX,
but for perfect extraction install the optional extra:  pip install pypdf
"""
from __future__ import annotations

import re
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree


def extract_text(path: str | Path) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in {".txt", ".md", ".markdown", ".text"}:
        return p.read_text(encoding="utf-8", errors="replace")
    if suffix == ".docx":
        return _docx_text(p)
    if suffix == ".pdf":
        return _pdf_text(p)
    raise ValueError(
        f"Unsupported file type: {suffix or '(none)'}. "
        "Use .txt, .md, .docx, or .pdf."
    )


def _docx_text(path: Path) -> str:
    # A .docx is a zip; the body lives in word/document.xml.
    # Paragraphs are <w:p>, text runs are <w:t>, tables are <w:tbl>.
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as z:
        try:
            xml_bytes = z.read("word/document.xml")
        except KeyError as exc:
            raise ValueError("Not a valid .docx file (missing word/document.xml).") from exc
        has_table = False
        root = ElementTree.fromstring(xml_bytes)
        if root.find(".//w:tbl", ns) is not None:
            has_table = True
    lines: list[str] = []
    for para in root.iter(f"{{{ns['w']}}}p"):
        text = "".join(t.text or "" for t in para.iter(f"{{{ns['w']}}}t"))
        lines.append(text)
    body = "\n".join(lines)
    if has_table:
        # Marker the scorer can see; ATS parsers often scramble table cells.
        body += "\n[ats-checker: table detected in docx]"
    return body


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return _pdf_text_fallback(path)
    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _pdf_text_fallback(path: Path) -> str:
    data = path.read_bytes()
    chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        raw = m.group(1)
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            pass
        # Text-showing operators: ( ... ) Tj  and  [ ( ... ) -10 ( ... ) ] TJ
        for s in re.findall(rb"\((?:\\.|[^()\\])*\)", raw):
            text = s[1:-1].decode("latin-1", errors="replace")
            text = text.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
            if text.strip():
                chunks.append(text)
        if b"Tj" in raw or b"TJ" in raw:
            chunks.append("\n")
    text = " ".join(chunks)
    text = re.sub(r"[ \t]+", " ", text)
    if len(text.strip()) < 50:
        raise ValueError(
            "Could not extract text from this PDF with the built-in parser. "
            "Install the optional dependency for full PDF support: pip install pypdf"
        )
    return text
