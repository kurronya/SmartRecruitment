"""Các kiểu dữ liệu vào/ra của API (đổi tên từ requests.py để không trùng thư viện `requests`)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

MAX_TEXT_CHARS = 300_000


class ExtractTextResponse(BaseModel):
    text: str


class GenerateEmbeddingRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    scrub_pii: bool = Field(True, description="Che email/SĐT/URL và gộp khoảng trắng trước khi tạo embedding.")


class GenerateEmbeddingResponse(BaseModel):
    embedding: list[float]
    model: str
    dimension: int


class ClassifyLevelRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS, description="Văn bản CV (ví dụ lấy từ /extract-text).")
    present_anchor: Optional[Literal["today", "cv_max_year"]] = Field(
        None, description="Cách tính mốc 'Present/Current'. Bỏ trống để dùng giá trị mặc định của dịch vụ."
    )
    use_model_fallback: bool = Field(True, description="Cho phép dùng mô hình học máy khi CV không có ngày tháng/số năm.")


class DateRangeInfo(BaseModel):
    text: str
    years: float
    present: bool


class ClassifyLevelResponse(BaseModel):
    level: Optional[str] = Field(None, description="Fresher/Intern | Junior | Middle | Senior, hoặc null nếu không đủ thông tin.")
    level_id: Optional[int] = Field(None, description="0..3 tương ứng với level.")
    method: Literal["date_ranges", "mentioned_years", "model", "insufficient_information"]
    years_estimate: Optional[float] = None
    mentioned_years: Optional[float] = None
    date_ranges: list[DateRangeInfo] = []
    excluded_ranges: int = 0
    probabilities: Optional[dict[str, float]] = None
    near_boundary: bool = False
    notes: list[str] = []
    present_anchor: str


class ExplainMatchRequest(BaseModel):
    cv_text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    jd_text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)


class ExplainMatchResponse(BaseModel):
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str]
    skill_coverage: Optional[float] = Field(None, description="Tỉ lệ skill của JD mà CV có (null nếu JD không có skill nào nhận ra được).")
    cv_years_stated: Optional[float] = None
    jd_years_required: Optional[float] = None
