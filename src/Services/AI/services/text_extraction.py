"""Đọc văn bản thô từ CV tải lên (PDF hoặc DOCX). Đây là phân tích file thông thường, không phải AI."""
from __future__ import annotations

import io

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader
from pypdf.errors import PyPdfError


def extract_text(file_content: bytes, file_name: str) -> str:
    lower = file_name.lower()
    if lower.endswith(".pdf"):
        return _extract_from_pdf(file_content)
    if lower.endswith(".docx"):
        return _extract_from_docx(file_content)
    raise ValueError(f"Unsupported file type: {file_name}. Only .pdf and .docx are supported.")


def _extract_from_pdf(file_content: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_content))
        if reader.is_encrypted:
            raise ValueError("The PDF is password-protected.")
        parts = [page.extract_text() or "" for page in reader.pages]
    except PyPdfError as e:
        raise ValueError(f"Could not read the PDF: {e}") from e
    return "\n".join(parts).strip()


def _iter_blocks(document):
    """Duyệt đoạn văn và bảng theo đúng thứ tự xuất hiện trong tài liệu."""
    for child in document.element.body.iterchildren():
        if child.tag.endswith("}sdt"):
            content = next((item for item in child.iterchildren() if item.tag.endswith("}sdtContent")), None)
            if content is not None:
                for block in content.iterchildren():
                    if block.tag.endswith("}p"):
                        yield Paragraph(block, document)
                    elif block.tag.endswith("}tbl"):
                        yield Table(block, document)
        elif child.tag.endswith("}p"):
            yield Paragraph(child, document)
        elif child.tag.endswith("}tbl"):
            yield Table(child, document)


def _extract_from_docx(file_content: bytes) -> str:
    try:
        document = Document(io.BytesIO(file_content))
    except Exception as e:  # file hỏng hoặc không phải docx thật
        raise ValueError(f"Could not read the DOCX: {e}") from e
    lines: list[str] = []
    for block in _iter_blocks(document):
        if isinstance(block, Paragraph):
            lines.append(block.text)
        else:
            for row in block.rows:
                cells = []
                seen_cells = []
                for cell in row.cells:
                    text = cell.text.strip()
                    if text and cell._tc not in seen_cells:      # ô gộp bị lặp lại nhiều lần
                        seen_cells.append(cell._tc)
                        cells.append(text)
                if cells:
                    lines.append(" | ".join(cells))
    return "\n".join(lines).strip()
