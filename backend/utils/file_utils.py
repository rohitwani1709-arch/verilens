"""
VeriLens - File Processing Utilities
"""

import hashlib
import os
import tempfile
import logging
import asyncio
import json
import numpy as np
from pathlib import Path
from typing import Optional

logger = logging.getLogger("verilens.utils")

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"}
AUDIO_TYPES = {"audio/mpeg", "audio/wav", "audio/ogg", "audio/flac", "audio/aac",
               "audio/mp4", "audio/x-wav"}
VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/x-msvideo", "video/webm",
               "video/mpeg", "video/x-matroska"}

EXTENSION_MAP = {
    ".jpg": "image", ".jpeg": "image", ".png": "image",
    ".webp": "image", ".bmp": "image",
    ".mp3": "audio", ".wav": "audio", ".ogg": "audio",
    ".flac": "audio", ".aac": "audio", ".m4a": "audio",
    ".mp4": "video", ".mov": "video", ".avi": "video",
    ".webm": "video", ".mkv": "video", ".mpeg": "video",
}


def sha256_of_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_stream(file_path: str, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def classify_file(filename: str, content_type: Optional[str] = None) -> str:
    ext = Path(filename).suffix.lower()
    if ext in EXTENSION_MAP:
        return EXTENSION_MAP[ext]
    if content_type:
        if content_type in IMAGE_TYPES: return "image"
        if content_type in AUDIO_TYPES: return "audio"
        if content_type in VIDEO_TYPES: return "video"
    return "unknown"


def make_temp_file(suffix: str = "") -> str:
    fd, path = tempfile.mkstemp(suffix=suffix, dir=tempfile.gettempdir())
    os.close(fd)
    return path


def secure_delete(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError as exc:
        logger.warning("Could not delete temp file %s: %s", path, exc)


def sanitize_for_json(obj):
    """
    Recursively convert NumPy types to native Python types so SQLAlchemy
    JSON columns can serialize them without TypeError.
    """
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def extract_audio_from_video(video_path: str) -> Optional[str]:
    """Extract audio track from video using ffmpeg. Returns WAV path or None."""
    try:
        import ffmpeg
    except ImportError:
        logger.warning("ffmpeg-python not installed")
        return None

    out_path = make_temp_file(suffix=".wav")
    try:
        (
            ffmpeg
            .input(video_path)
            .output(
                out_path,
                format="wav",
                acodec="pcm_s16le",
                ar="16000",
                ac="1",
                loglevel="error",
            )
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
        if os.path.getsize(out_path) < 1024:
            secure_delete(out_path)
            return None
        return out_path
    except Exception as exc:
        # ffmpeg not in PATH or no audio track — handle gracefully
        logger.warning("ffmpeg extraction failed (ffmpeg may not be in PATH): %s", exc)
        secure_delete(out_path)
        return None


async def write_upload_to_temp(file_data: bytes, suffix: str = "") -> str:
    path = make_temp_file(suffix=suffix)
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _write_bytes, path, file_data)
    return path


def _write_bytes(path: str, data: bytes) -> None:
    with open(path, "wb") as f:
        f.write(data)
