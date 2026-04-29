"""
VeriLens - FastAPI Backend
Zero-retention • Chunked uploads • SHA-256 cache • Cross-modal forensics • URL analysis
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from fastapi import FastAPI, File, UploadFile, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.database import init_db, get_db, AnalysisResult
from services.vision_forensics import analyze_visual
from services.audio_forensics import analyze_audio
from services.cross_modal import compute_verdict
from services.url_forensics import analyze_url
from utils.file_utils import (
    sha256_of_bytes, classify_file, make_temp_file,
    secure_delete, extract_audio_from_video, sanitize_for_json,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("verilens.api")

MAX_FILE_BYTES = 500 * 1024 * 1024

app = FastAPI(title="VeriLens API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await init_db()
    logger.info("VeriLens API started — database ready.")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "VeriLens"}


# ---------------------------------------------------------------------------
# File analysis endpoint
# ---------------------------------------------------------------------------

@app.post("/analyze")
async def analyze_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    start_ms = time.time()

    raw_bytes = await file.read(MAX_FILE_BYTES + 1)
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise HTTPException(413, "File exceeds 500 MB limit")

    file_size = len(raw_bytes)
    filename  = file.filename or "unknown"
    ctype     = file.content_type or ""
    file_type = classify_file(filename, ctype)

    if file_type == "unknown":
        raise HTTPException(415, f"Unsupported file type: {filename}")

    # SHA-256 cache check
    file_hash = sha256_of_bytes(raw_bytes)
    cached = await db.execute(
        select(AnalysisResult).where(AnalysisResult.file_hash == file_hash)
    )
    cached_row = cached.scalar_one_or_none()
    if cached_row:
        logger.info("Cache HIT for %s", file_hash[:12])
        return _row_to_response(cached_row, cached=True)

    suffix     = Path(filename).suffix or _ext_for_type(file_type)
    temp_media = make_temp_file(suffix=suffix)
    temp_audio = None

    try:
        with open(temp_media, "wb") as f:
            f.write(raw_bytes)
        del raw_bytes

        visual_result = None
        audio_result  = None

        if file_type == "image":
            visual_result = await _run_in_thread(analyze_visual, temp_media, "image")
        elif file_type == "audio":
            audio_result = await _run_in_thread(analyze_audio, temp_media)
        elif file_type == "video":
            temp_audio = await asyncio.get_event_loop().run_in_executor(
                None, extract_audio_from_video, temp_media
            )
            tasks = [_run_in_thread(analyze_visual, temp_media, "video")]
            if temp_audio:
                tasks.append(_run_in_thread(analyze_audio, temp_audio))
            results = await asyncio.gather(*tasks, return_exceptions=True)
            visual_result = results[0] if not isinstance(results[0], Exception) else None
            if temp_audio and len(results) > 1:
                audio_result = results[1] if not isinstance(results[1], Exception) else None

        verdict_data = compute_verdict(visual_result, audio_result, file_type)
        elapsed_ms   = int((time.time() - start_ms) * 1000)

        # ── KEY FIX: sanitize NumPy bools/floats before JSON storage ────────
        visual_details_clean = sanitize_for_json((visual_result or {}).get("details"))
        audio_details_clean  = sanitize_for_json((audio_result  or {}).get("details"))
        # ────────────────────────────────────────────────────────────────────

        row = AnalysisResult(
            file_hash            = file_hash,
            filename             = filename,
            file_type            = file_type,
            file_size_bytes      = file_size,
            verdict              = verdict_data["verdict"],
            confidence           = verdict_data["confidence"],
            explanation          = verdict_data["explanation"],
            visual_score         = verdict_data["visual_score"],
            audio_score          = verdict_data["audio_score"],
            visual_details       = visual_details_clean,
            audio_details        = audio_details_clean,
            cross_modal_conflict = str(verdict_data["cross_modal_conflict"]).lower(),
            low_quality_flag     = str(verdict_data["low_quality_flag"]).lower(),
            processing_ms        = elapsed_ms,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)

        logger.info("Analysis complete: %s -> %s (%.3f) in %dms",
                    filename, verdict_data["verdict"], verdict_data["confidence"], elapsed_ms)
        return _row_to_response(row, cached=False)

    finally:
        secure_delete(temp_media)
        if temp_audio:
            secure_delete(temp_audio)


# ---------------------------------------------------------------------------
# URL analysis endpoint
# ---------------------------------------------------------------------------

class URLRequest(BaseModel):
    url: str


@app.post("/analyze-url")
async def analyze_url_endpoint(body: URLRequest, db: AsyncSession = Depends(get_db)):
    start_ms = time.time()
    url = body.url.strip()

    if not url:
        raise HTTPException(400, "URL cannot be empty")

    # Cache by SHA-256 of the normalized URL
    url_hash = sha256_of_bytes(url.encode())
    cached = await db.execute(
        select(AnalysisResult).where(AnalysisResult.file_hash == url_hash)
    )
    cached_row = cached.scalar_one_or_none()
    if cached_row:
        return _row_to_response(cached_row, cached=True)

    result = await analyze_url(url)
    elapsed_ms = int((time.time() - start_ms) * 1000)

    row = AnalysisResult(
        file_hash            = url_hash,
        filename             = url[:255],
        file_type            = "url",
        file_size_bytes      = len(url.encode()),
        verdict              = result["verdict"],
        confidence           = result["confidence"],
        explanation          = result["explanation"],
        visual_score         = None,
        audio_score          = None,
        visual_details       = sanitize_for_json(result.get("details")),
        audio_details        = None,
        cross_modal_conflict = "false",
        low_quality_flag     = "false",
        processing_ms        = elapsed_ms,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    response = _row_to_response(row, cached=False)
    response["url_details"] = result.get("details", {})
    return response


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

@app.get("/history")
async def get_history(limit: int = 20, offset: int = 0, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AnalysisResult)
        .order_by(AnalysisResult.analyzed_at.desc())
        .limit(min(limit, 100))
        .offset(offset)
    )
    rows = result.scalars().all()
    return {"items": [_row_to_response(r, cached=False) for r in rows], "total": len(rows)}


@app.get("/history/{file_hash}")
async def get_by_hash(file_hash: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AnalysisResult).where(AnalysisResult.file_hash == file_hash)
    )
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(404, "Hash not found")
    return _row_to_response(row, cached=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _run_in_thread(fn, *args):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, fn, *args)


def _ext_for_type(t: str) -> str:
    return {"image": ".jpg", "audio": ".wav", "video": ".mp4"}.get(t, ".bin")


def _row_to_response(row: AnalysisResult, cached: bool) -> dict:
    return {
        "id":                   row.id,
        "file_hash":            row.file_hash,
        "filename":             row.filename,
        "file_type":            row.file_type,
        "file_size_bytes":      row.file_size_bytes,
        "verdict":              row.verdict,
        "confidence":           row.confidence,
        "explanation":          row.explanation,
        "visual_score":         row.visual_score,
        "audio_score":          row.audio_score,
        "visual_details":       row.visual_details,
        "audio_details":        row.audio_details,
        "cross_modal_conflict": row.cross_modal_conflict == "true",
        "low_quality_flag":     row.low_quality_flag == "true",
        "processing_ms":        row.processing_ms,
        "analyzed_at":          row.analyzed_at.isoformat() if row.analyzed_at else None,
        "cached":               cached,
    }