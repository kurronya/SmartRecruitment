"""SmartRecruitment AI Service.

Endpoint:
  GET  /health
  POST /extract-text         đọc văn bản từ CV (PDF/DOCX)
  POST /generate-embedding   embedding zero-shot cho CV/JD (matching tính cosine ở phía .NET)
  POST /classify-level       ước lượng level ứng viên (xem services/level_estimator.py)
  POST /explain-match        skill khớp/thiếu giữa CV và JD (giải thích, không dùng để chấm điểm)

Không ghi nội dung CV vào log.
"""
from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile

from config import get_settings
from models import embedding_model
from schemas.schemas import (
    ClassifyLevelRequest,
    ClassifyLevelResponse,
    DateRangeInfo,
    ExplainMatchRequest,
    ExplainMatchResponse,
    ExtractTextResponse,
    GenerateEmbeddingRequest,
    GenerateEmbeddingResponse,
)
from services.fallback import get_fallback
from services.level_estimator import estimate_level
from services.preprocessing import prepare_text
from services.skills import explain_match
from services.text_extraction import extract_text

logger = logging.getLogger("ai_service")
logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    get_fallback()                      # nhẹ, nạp luôn (hoặc ghi cảnh báo nếu thiếu file)
    if s.preload_models:
        try:
            embedding_model.warm_up()
        except Exception:
            logger.exception("Chưa nạp được embedding model; sẽ thử lại ở request đầu tiên.")
    yield


app = FastAPI(title="SmartRecruitment AI Service", version="0.2.0", lifespan=lifespan)


def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Nếu đặt AI_SERVICE_API_KEY thì mọi endpoint (trừ /health) cần header X-API-Key."""
    expected = get_settings().api_key
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")


@app.get("/health")
def health_check():
    s = get_settings()
    return {
        "status": "ok",
        "embedding_model": s.embedding_model,
        "level_fallback": s.level_fallback if get_fallback() is not None else "none",
        "present_anchor": s.present_anchor,
    }


@app.post("/extract-text", response_model=ExtractTextResponse, dependencies=[Depends(require_api_key)])
async def extract_text_endpoint(file: UploadFile = File(...)):
    max_upload_bytes = get_settings().max_upload_bytes
    content = await file.read(max_upload_bytes + 1)
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_upload_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file is too large.")
    try:
        text = extract_text(content, file.filename or "")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not text:
        raise HTTPException(status_code=422, detail="No text could be extracted from the file.")
    return ExtractTextResponse(text=text)


@app.post("/generate-embedding", response_model=GenerateEmbeddingResponse, dependencies=[Depends(require_api_key)])
def generate_embedding_endpoint(request: GenerateEmbeddingRequest):
    text = prepare_text(request.text) if request.scrub_pii else request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text must not be empty.")
    try:
        embedding = embedding_model.generate_embedding(text)
    except Exception:
        logger.exception("Embedding failed")
        raise HTTPException(status_code=503, detail="Embedding model is not available.")
    return GenerateEmbeddingResponse(embedding=embedding, model=get_settings().embedding_model, dimension=len(embedding))


@app.post("/classify-level", response_model=ClassifyLevelResponse, dependencies=[Depends(require_api_key)])
def classify_level_endpoint(request: ClassifyLevelRequest):
    text = prepare_text(request.text)
    if len(text.split()) < 10:
        raise HTTPException(status_code=422, detail="Text is too short to analyse.")
    fallback = get_fallback() if request.use_model_fallback else None
    anchor = request.present_anchor or get_settings().present_anchor
    try:
        result = estimate_level(text, fallback=fallback, present_anchor=anchor)
    except Exception:
        # lỗi của mô hình dự phòng không được làm hỏng kết quả dựa trên ngày tháng
        logger.exception("Fallback model failed; retrying without it")
        result = estimate_level(text, fallback=None, present_anchor=anchor)
        result.notes.append("The fallback model failed and was skipped.")
    return ClassifyLevelResponse(
        level=result.level, level_id=result.level_id, method=result.method,
        years_estimate=None if result.years_estimate is None else round(result.years_estimate, 2),
        mentioned_years=None if result.mentioned_years is None else round(result.mentioned_years, 2),
        date_ranges=[DateRangeInfo(text=r.text, years=round(r.years, 2), present=r.present) for r in result.ranges],
        excluded_ranges=result.excluded_ranges, probabilities=result.probabilities,
        near_boundary=result.near_boundary, notes=result.notes, present_anchor=result.present_anchor,
    )


@app.post("/explain-match", response_model=ExplainMatchResponse, dependencies=[Depends(require_api_key)])
def explain_match_endpoint(request: ExplainMatchRequest):
    return ExplainMatchResponse(**explain_match(prepare_text(request.cv_text), prepare_text(request.jd_text)))
