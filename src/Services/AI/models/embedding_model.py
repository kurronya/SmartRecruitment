"""Embedding CV/JD bằng sentence-transformers (zero-shot, không fine-tune).

Mặc định dùng BAAI/bge-small-en-v1.5 (384 chiều, đọc tối đa 512 token), model được chọn ở notebook 01/02.
Đổi model bằng biến môi trường EMBEDDING_MODEL. LƯU Ý: nếu đổi model thì các vector đã lưu trong CSDL
không còn so sánh được với vector mới, phải tạo lại toàn bộ.
"""
from __future__ import annotations

import logging
from functools import lru_cache

from config import get_settings

logger = logging.getLogger("ai_service.embedding")


@lru_cache
def _get_model():
    from sentence_transformers import SentenceTransformer

    s = get_settings()
    logger.info("Nạp embedding model %s ...", s.embedding_model)
    model = SentenceTransformer(s.embedding_model)
    model.max_seq_length = s.embedding_max_seq
    return model


def warm_up() -> None:
    _get_model()


def generate_embedding(text: str) -> list[float]:
    """Vector đã chuẩn hoá độ dài 1. Văn bản dài hơn max_seq_length bị cắt phần cuối."""
    vec = _get_model().encode(text, normalize_embeddings=True)
    return vec.tolist()
