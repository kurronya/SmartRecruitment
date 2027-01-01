"""Trích skill IT từ văn bản và giải thích mức khớp giữa CV và JD (khớp / thiếu / dư).

Danh sách skill nằm trong `skills_lexicon.json` (tên chuẩn -> các cách viết khác). Đây là
danh sách làm tay, KHÔNG đầy đủ: skill ngoài danh sách sẽ không được nhận ra.
Dùng để GIẢI THÍCH kết quả matching, không dùng để chấm điểm (kết quả notebook 02 cho thấy
điểm lai không hơn embedding thuần khi đánh giá đúng cách).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from services.level_estimator import years_mentioned

_LEXICON_PATH = Path(__file__).with_name("skills_lexicon.json")


@lru_cache
def _compiled() -> dict[str, re.Pattern]:
    lexicon = json.loads(_LEXICON_PATH.read_text(encoding="utf-8"))
    out = {}
    for canon, aliases in lexicon.items():
        parts = [r"(?<![\w])" + re.escape(a) + r"(?![\w])" for a in sorted(aliases, key=len, reverse=True)]
        out[canon] = re.compile("|".join(parts), re.I)
    return out


def extract_skills(text: str) -> set[str]:
    return {canon for canon, rx in _compiled().items() if rx.search(text)}


def explain_match(cv_text: str, jd_text: str) -> dict:
    cv_sk, jd_sk = extract_skills(cv_text), extract_skills(jd_text)
    coverage: Optional[float] = (len(cv_sk & jd_sk) / len(jd_sk)) if jd_sk else None
    return {
        "matched_skills": sorted(cv_sk & jd_sk),
        "missing_skills": sorted(jd_sk - cv_sk),
        "extra_skills": sorted(cv_sk - jd_sk),
        "skill_coverage": coverage,
        "cv_years_stated": years_mentioned(cv_text),
        "jd_years_required": years_mentioned(jd_text),
    }
