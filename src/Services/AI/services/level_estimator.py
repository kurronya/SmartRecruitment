"""Ước lượng level ứng viên (Fresher/Intern, Junior, Middle, Senior) từ văn bản CV.

Thứ tự ưu tiên (đã cố định trước khi đánh giá trên tập gold, xem notebook 03c):
  1. `date_ranges`: cộng các khoảng thời gian làm việc có trong CV (cần >= 2 khoảng hợp lệ).
  2. `mentioned_years`: số năm CV tự ghi, ví dụ "5 years of experience".
  3. `model`: mô hình học máy dự phòng (nếu được bật). Nếu không có -> level = None.

Mốc level: <1 năm Fresher/Intern, 1 đến <3 Junior, 3 đến <5 Middle, từ 5 trở lên Senior.

Lưu ý quan trọng về "Present/Current":
  - present_anchor="cv_max_year": mốc kết thúc của việc đang làm = năm lớn nhất xuất hiện trong CV
    (tối thiểu 1 năm). Đây là cách tính đã dùng khi gán nhãn và đánh giá tập gold.
  - present_anchor="today": mốc kết thúc = ngày hiện tại. Phù hợp với CV vừa được tải lên,
    nhưng CHƯA được kiểm chứng trên dữ liệu có nhãn.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional, Protocol

LEVELS = ["Fresher/Intern", "Junior", "Middle", "Senior"]
BOUNDARIES = (1.0, 3.0, 5.0)


class LevelFallback(Protocol):
    name: str

    def predict_proba(self, text: str) -> list[float]:
        """Trả về xác suất 4 lớp theo thứ tự LEVELS."""
        ...


def years_to_level(y: float) -> int:
    return 0 if y < 1 else 1 if y < 3 else 2 if y < 5 else 3


# ------------------------------------------------------------------ ngày tháng
_MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_MON_ABBR = [""] + [m.title() for m in _MON]
_MONTH_PAT = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_YEAR_PAT = r"(?:19|20)\d{2}"
_NUMDATE = re.compile(r"(?<!\d)(0?[1-9]|1[0-2])/((?:19|20)\d{2})(?!\d)")
_YEAR_ANY = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
_RANGE_RE = re.compile(
    rf"(?:(?P<sm>{_MONTH_PAT})\.?,?\s+)?(?<!\d)(?P<sy>{_YEAR_PAT})(?!\d)\s*(?:-|–|—|to|until|through)\s*"
    rf"(?:(?P<em>{_MONTH_PAT})\.?,?\s+)?(?:(?P<ey>{_YEAR_PAT})(?!\d)|(?P<pres>till date|present|current|now|today|ongoing))",
    re.I,
)
# Từ khoá học tập/thực tập: mỗi từ khoá được gán cho khoảng thời gian gần nhất với nó.
_EDU_RE = re.compile(
    r"(?:universit|college|bachelor|master(?:'?s)?\s+(?:of|degree|in)\b|\bm\.?sc\b|\bb\.?sc\b|degree|diploma|\bschool\b|"
    r"academy|institute|\bgpa\b|graduat|certificat|coursera|udemy|bootcamp|"
    r"(?-i:\b[Ii]ntern(?:ship)?s?(?![a-z])|\bINTERN(?:SHIP)?S?(?![A-Z]))|\btrainee\b)",
    re.I,
)
_YR_RE = re.compile(r"(\d{1,2}(?:[.,]\d)?)\s*\+?\s*(?:years?|yrs?)\b(?!\s*old)", re.I)
_MO_RE = re.compile(r"(\d{1,2})\s*\+?\s*months?\b", re.I)


def _month(s: Optional[str]) -> Optional[int]:
    return _MON[s[:3].lower()] if s else None


@dataclass
class DateRange:
    text: str
    start: float          # năm dạng số thập phân, ví dụ 2015.5 = giữa năm 2015
    end: float
    present: bool = False

    @property
    def years(self) -> float:
        return self.end - self.start


@dataclass
class RangeScan:
    kept: list[DateRange] = field(default_factory=list)
    excluded: list[DateRange] = field(default_factory=list)   # bị loại vì gần từ khoá học tập/thực tập


def scan_date_ranges(text: str, present_anchor: str = "today", today: Optional[date] = None) -> RangeScan:
    today = today or date.today()
    t = _NUMDATE.sub(lambda m: f"{_MON_ABBR[int(m.group(1))]} {m.group(2)}", text)
    max_year = 2026 if present_anchor == "cv_max_year" else today.year
    years_all = [int(y) for y in _YEAR_ANY.findall(t) if 1980 <= int(y) <= max_year]
    anchor_year = max(years_all) if years_all else None
    today_dec = today.year + (today.month - 1) / 12

    items: list[list] = []     # [vị trí đầu, vị trí cuối, DateRange, bị loại?]
    for m in _RANGE_RE.finditer(t):
        sy = int(m.group("sy"))
        sm = _month(m.group("sm"))
        present = bool(m.group("pres"))
        if not (1980 <= sy <= max_year):
            continue
        s_start = sy + (sm - 1) / 12 if sm else float(sy)

        if present and present_anchor == "today":
            end = today_dec
            if end <= s_start:
                continue
            rng = DateRange(m.group(0).strip()[:60], s_start, end, True)
        else:
            ey = anchor_year if present else int(m.group("ey"))
            em = None if present else _month(m.group("em"))
            if ey is None or ey < sy:
                continue
            if not present and ey > max_year:
                continue
            if sm and em:
                s, e = sy + (sm - 1) / 12, ey + em / 12
            elif sm or em:
                s = sy + (sm - 1) / 12 if sm else float(sy)
                e = ey + em / 12 if em else ey + (sm - 1) / 12
            else:
                s, e = float(sy), float(ey)
            dur = e - s
            if present:
                dur = max(dur, 1.0)
            elif dur <= 0:
                dur = 0.5
            rng = DateRange(m.group(0).strip()[:60], s, s + dur, present)
        items.append([m.start(), m.end(), rng, False])

    scan = RangeScan()
    if not items:
        return scan
    for h in _EDU_RE.finditer(t):
        p = h.start()
        best, best_d = None, None
        for k, (a, b, _, _) in enumerate(items):
            if a <= p < b:
                d = 0
            elif p >= b and p - b <= 80:
                d = p - b
            elif p < a and a - p <= 30:
                d = a - p
            else:
                continue
            if best_d is None or d < best_d:
                best, best_d = k, d
        if best is not None:
            items[best][3] = True
    for _, _, rng, flagged in items:
        (scan.excluded if flagged else scan.kept).append(rng)
    return scan


def union_years(ranges: list[DateRange]) -> Optional[float]:
    """Tổng độ dài của hợp các khoảng (khoảng chồng nhau chỉ tính một lần)."""
    if not ranges:
        return None
    iv = sorted((r.start, r.end) for r in ranges)
    total, (cs, ce) = 0.0, iv[0]
    for s, e in iv[1:]:
        if s <= ce:
            ce = max(ce, e)
        else:
            total += ce - cs
            cs, ce = s, e
    total += ce - cs
    return float(total) if total <= 45 else None


def years_mentioned(text: str, cap: int = 40) -> Optional[float]:
    """Số năm lớn nhất được ghi thẳng trong văn bản ("5+ years", "18 months")."""
    vals = [float(m.group(1).replace(",", ".")) for m in _YR_RE.finditer(text)]
    vals += [int(m.group(1)) / 12 for m in _MO_RE.finditer(text)]
    vals = [v for v in vals if 0 < v <= cap]
    return max(vals) if vals else None


# ------------------------------------------------------------------ kết quả
@dataclass
class LevelResult:
    level_id: Optional[int]
    level: Optional[str]
    method: str                                  # date_ranges | mentioned_years | model | insufficient_information
    years_estimate: Optional[float] = None
    mentioned_years: Optional[float] = None
    ranges: list[DateRange] = field(default_factory=list)
    excluded_ranges: int = 0
    probabilities: Optional[dict[str, float]] = None
    near_boundary: bool = False
    notes: list[str] = field(default_factory=list)
    present_anchor: str = "today"


def estimate_level(
    text: str,
    fallback: Optional[LevelFallback] = None,
    present_anchor: str = "today",
    today: Optional[date] = None,
) -> LevelResult:
    """`text` nên đã qua services.preprocessing.prepare_text."""
    scan = scan_date_ranges(text, present_anchor=present_anchor, today=today)
    date_years = union_years(scan.kept)
    mention = years_mentioned(text)
    res = LevelResult(
        level_id=None, level=None, method="insufficient_information",
        mentioned_years=mention, ranges=scan.kept, excluded_ranges=len(scan.excluded),
        present_anchor=present_anchor,
    )
    if len(text.split()) < 30:
        res.notes.append("Text is very short; the estimate may be unreliable.")

    if len(scan.kept) >= 2 and date_years is not None:
        res.method, res.years_estimate = "date_ranges", date_years
        if mention is not None and abs(mention - date_years) >= 2:
            res.notes.append(
                f"The CV states about {mention:g} years of experience but its dated work history adds up to about "
                f"{date_years:.1f} years; the dated history was used."
            )
    elif mention is not None:
        res.method, res.years_estimate = "mentioned_years", mention
        res.notes.append("Based on a number of years written in the CV text, not on dated work history.")
    elif fallback is not None:
        probs = fallback.predict_proba(text)
        k = max(range(len(probs)), key=lambda i: probs[i])
        res.method = "model"
        res.level_id, res.level = k, LEVELS[k]
        res.probabilities = {LEVELS[i]: float(probs[i]) for i in range(len(LEVELS))}
        res.notes.append("No dated work history or stated years were found; a text classifier trained on a different "
                         "kind of data was used, so treat this as a weak signal.")
        return res
    else:
        res.notes.append("No dated work history or stated years were found and no fallback model is enabled.")
        return res

    res.level_id = years_to_level(res.years_estimate)
    res.level = LEVELS[res.level_id]
    res.near_boundary = any(abs(res.years_estimate - b) <= 0.5 for b in BOUNDARIES)
    if res.near_boundary:
        res.notes.append("The estimate is within half a year of a level boundary (1, 3 or 5 years).")
    if present_anchor == "today" and any(r.present for r in scan.kept):
        res.notes.append("Ongoing roles were counted up to today's date.")
    return res
