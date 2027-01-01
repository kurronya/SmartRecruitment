"""Cấu hình dịch vụ, đọc từ biến môi trường (hoặc file .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    embedding_model: str          # model sentence-transformers dùng cho /generate-embedding
    embedding_max_seq: int        # số token tối đa model đọc
    level_fallback: str           # "tfidf" | "distilbert" | "none"
    artifacts_dir: str            # thư mục chứa mô hình đã train (tfidf_lr.joblib, level_distilbert/)
    present_anchor: str           # "today" | "cv_max_year" (xem README)
    api_key: str | None           # nếu đặt, mọi endpoint (trừ /health) yêu cầu header X-API-Key
    preload_models: bool          # nạp model khi khởi động để request đầu tiên không bị chậm
    max_upload_bytes: int         # giới hạn dung lượng file CV tải lên


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


@lru_cache
def get_settings() -> Settings:
    anchor = os.getenv("PRESENT_ANCHOR", "today").strip().lower()
    if anchor not in ("today", "cv_max_year"):
        anchor = "today"
    fallback = os.getenv("LEVEL_FALLBACK", "tfidf").strip().lower()
    if fallback not in ("tfidf", "distilbert", "none"):
        fallback = "tfidf"
    return Settings(
        embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5"),
        embedding_max_seq=int(os.getenv("EMBEDDING_MAX_SEQ", "512")),
        level_fallback=fallback,
        artifacts_dir=os.getenv("ARTIFACTS_DIR", "artifacts"),
        present_anchor=anchor,
        api_key=os.getenv("AI_SERVICE_API_KEY") or None,
        preload_models=_bool("PRELOAD_MODELS", "1"),
        max_upload_bytes=int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024,
    )
