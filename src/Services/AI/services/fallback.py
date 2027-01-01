"""Mô hình học máy dự phòng cho /classify-level (chỉ dùng khi CV không có ngày tháng và không ghi số năm).

Hai lựa chọn, chọn bằng biến môi trường LEVEL_FALLBACK:
  - "tfidf":      TF-IDF + Logistic Regression (nhẹ, chạy tốt trên máy yếu). Mặc định.
  - "distilbert": DistilBERT đã fine-tune ở notebook 03b (cần cài torch + transformers, nặng hơn).
  - "none":       không dùng mô hình; /classify-level trả level = null khi thiếu thông tin.

Cả hai mô hình được train trên Djinni (đoạn giới thiệu ngắn, nhãn là số năm tự khai) và
khi đánh giá trên CV đầy đủ chỉ hơn mốc "luôn đoán Senior" một chút. Vì vậy chỉ coi đây là tín hiệu yếu.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Optional

from config import get_settings
from services.level_estimator import LEVELS, LevelFallback

logger = logging.getLogger("ai_service.fallback")


class TfidfFallback:
    name = "tfidf_lr"

    def __init__(self, path: Path):
        import joblib

        bundle = joblib.load(path)
        self._vec, self._clf = bundle["vectorizer"], bundle["clf"]

    def predict_proba(self, text: str) -> list[float]:
        p = self._clf.predict_proba(self._vec.transform([text]))[0]
        out = [0.0] * len(LEVELS)
        for cls, prob in zip(self._clf.classes_, p):
            out[int(cls)] = float(prob)
        return out


class DistilBertFallback:
    name = "distilbert"

    def __init__(self, directory: Path):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._torch = torch
        cfg_path = directory / "level_labels.json"
        self._max_len = json.loads(cfg_path.read_text(encoding="utf-8")).get("max_len", 320) if cfg_path.exists() else 320
        self._tok = AutoTokenizer.from_pretrained(str(directory))
        self._model = AutoModelForSequenceClassification.from_pretrained(str(directory)).eval()

    def predict_proba(self, text: str) -> list[float]:
        enc = self._tok(text, truncation=True, max_length=self._max_len, return_tensors="pt")
        with self._torch.no_grad():
            logits = self._model(**enc).logits
        return [float(x) for x in self._torch.softmax(logits.float(), dim=-1)[0]]


@lru_cache
def get_fallback() -> Optional[LevelFallback]:
    """Nạp mô hình dự phòng một lần. Trả về None nếu tắt hoặc không tìm thấy file."""
    s = get_settings()
    base = Path(s.artifacts_dir)
    try:
        if s.level_fallback == "tfidf":
            path = base / "tfidf_lr.joblib"
            if not path.exists():
                logger.warning("Không thấy %s -> chạy không có mô hình dự phòng.", path)
                return None
            return TfidfFallback(path)
        if s.level_fallback == "distilbert":
            directory = base / "level_distilbert"
            if not directory.exists():
                logger.warning("Không thấy thư mục %s -> chạy không có mô hình dự phòng.", directory)
                return None
            return DistilBertFallback(directory)
    except Exception:
        logger.exception("Không nạp được mô hình dự phòng -> chạy không có mô hình dự phòng.")
    return None
