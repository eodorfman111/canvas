"""Syllabus text extraction for uploaded files.

Schools that block API tokens also block `syllabus_body`, so syllabi arrive as the files the
professor handed out: PDF, Word, or plain text.
"""

import io
import re
import zipfile
from xml.etree import ElementTree

MAX_UPLOAD_BYTES = 10 * 1024 * 1024

_DOCX_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_WHITESPACE = re.compile(r"[ \t]+")
_BLANK_LINES = re.compile(r"\n{3,}")


class UnsupportedSyllabus(ValueError):
    """Raised when a file cannot be turned into syllabus text."""


def tidy(text: str) -> str:
    lines = [_WHITESPACE.sub(" ", line).strip() for line in text.replace("\r\n", "\n").split("\n")]
    return _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


def extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def extract_docx(data: bytes) -> str:
    """Read paragraph and table text straight out of the OOXML part."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            document = archive.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise UnsupportedSyllabus("That .docx file could not be read") from exc

    root = ElementTree.fromstring(document)
    paragraphs = []
    for paragraph in root.iter(f"{_DOCX_NS}p"):
        runs = [node.text or "" for node in paragraph.iter(f"{_DOCX_NS}t")]
        paragraphs.append("".join(runs))
    return "\n".join(paragraphs)


def extract_text(filename: str, data: bytes) -> str:
    if len(data) > MAX_UPLOAD_BYTES:
        raise UnsupportedSyllabus("Syllabus files must be under 10 MB")

    name = filename.lower()
    if name.endswith(".pdf") or data[:5] == b"%PDF-":
        text = extract_pdf(data)
    elif name.endswith(".docx"):
        text = extract_docx(data)
    elif name.endswith((".txt", ".md", ".html", ".htm")):
        text = data.decode("utf-8", errors="replace")
    else:
        raise UnsupportedSyllabus("Upload a PDF, .docx, .txt or .md file")

    text = tidy(text)
    if not text:
        raise UnsupportedSyllabus(
            "No text found in that file — scanned PDFs need to be exported as text first"
        )
    return text
