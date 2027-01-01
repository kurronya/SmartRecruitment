import io

import pytest
from docx import Document

from services.text_extraction import extract_text


def _docx_bytes():
    d = Document()
    d.add_paragraph("Jane Doe")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "Python Developer"
    t.rows[0].cells[1].text = "2018 - 2021"
    d.add_paragraph("Skills: Python, SQL")
    buf = io.BytesIO(); d.save(buf)
    return buf.getvalue()


def test_docx_includes_tables_in_order():
    text = extract_text(_docx_bytes(), "cv.docx")
    assert text.splitlines() == ["Jane Doe", "Python Developer | 2018 - 2021", "Skills: Python, SQL"]


def test_unsupported_and_broken_files():
    with pytest.raises(ValueError):
        extract_text(b"hello", "cv.txt")
    with pytest.raises(ValueError):
        extract_text(b"not a real pdf", "cv.pdf")
    with pytest.raises(ValueError):
        extract_text(b"not a real docx", "cv.docx")
