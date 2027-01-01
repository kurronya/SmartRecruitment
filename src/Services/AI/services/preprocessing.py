"""Làm sạch văn bản CV trước khi phân tích hoặc tạo embedding.

Giống hàm `scrub` đã dùng trong các notebook 02/03: che email, URL, số điện thoại
(không che các khoảng năm như "2012 - 2022") và gộp khoảng trắng/xuống dòng.
"""
from __future__ import annotations

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_URL = re.compile(r"(https?://|www\.)\S+")
_PHONE = re.compile(r"(?<!\d)(\+?\d[\d\s().-]{7,}\d)(?!\d)")


def _phone_repl(m: re.Match) -> str:
    s = m.group(0)
    digits = sum(ch.isdigit() for ch in s)
    tokens = [x for x in re.split(r"\D+", s) if x]
    only_years = all(len(x) == 4 and 1950 <= int(x) <= 2035 for x in tokens)
    return s if (digits < 9 or only_years) else " "


def scrub(text: str) -> str:
    text = _EMAIL.sub(" ", text)
    text = _URL.sub(" ", text)
    text = _PHONE.sub(_phone_repl, text)
    return re.sub(r"\s+", " ", text).strip()


def prepare_text(text: str) -> str:
    """Văn bản chuẩn dùng cho mọi bước phân tích (khớp với lúc đánh giá ở notebook)."""
    return scrub(text)
