import io
import zipfile

import pytest

from app.syllabus import UnsupportedSyllabus, extract_text, tidy

DOCX_XML = """<?xml version="1.0"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>SPN 1131 </w:t></w:r><w:r><w:t>Syllabus</w:t></w:r></w:p>
    <w:p><w:r><w:t>Attendance is required.</w:t></w:r></w:p>
  </w:body>
</w:document>
"""


def make_docx() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", DOCX_XML)
    return buffer.getvalue()


def test_tidy_collapses_runs_of_whitespace_and_blank_lines():
    assert tidy("A   b\n\n\n\nc  \n") == "A b\n\nc"


def test_extract_docx_joins_runs_and_paragraphs():
    text = extract_text("SPN1131.docx", make_docx())
    assert text == "SPN 1131 Syllabus\nAttendance is required."


def test_extract_plain_text():
    assert extract_text("notes.md", b"# Course\n\nGrading: 40% exams\n") == (
        "# Course\n\nGrading: 40% exams"
    )


def test_unknown_extension_is_rejected():
    with pytest.raises(UnsupportedSyllabus, match="PDF"):
        extract_text("syllabus.pages", b"whatever")


def test_empty_extraction_is_rejected():
    with pytest.raises(UnsupportedSyllabus, match="No text"):
        extract_text("blank.txt", b"   \n\n  ")


def test_oversized_upload_is_rejected():
    with pytest.raises(UnsupportedSyllabus, match="10 MB"):
        extract_text("big.txt", b"x" * (10 * 1024 * 1024 + 1))


def test_corrupt_docx_is_rejected():
    with pytest.raises(UnsupportedSyllabus, match="could not be read"):
        extract_text("broken.docx", b"not a zip")
