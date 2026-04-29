"""
VeriLens - Database Models & Schema
SQLite + SQLAlchemy async engine
"""

from sqlalchemy import Column, String, Float, Integer, DateTime, Text, JSON
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import os

DATABASE_URL = "sqlite+aiosqlite:///./verilens.db"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id = Column(Integer, primary_key=True, index=True)
    file_hash = Column(String(64), unique=True, index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)  # image | audio | video
    file_size_bytes = Column(Integer, nullable=False)

    # Final verdict
    verdict = Column(String(20), nullable=False)  # Real | Fake | Suspicious
    confidence = Column(Float, nullable=False)      # 0.0 – 1.0
    explanation = Column(Text, nullable=True)

    # Per-modality scores
    visual_score = Column(Float, nullable=True)
    audio_score = Column(Float, nullable=True)

    # Detailed forensic breakdown stored as JSON
    visual_details = Column(JSON, nullable=True)
    audio_details = Column(JSON, nullable=True)

    # Cross-modal flags
    cross_modal_conflict = Column(String(5), default="false")  # "true"/"false"
    low_quality_flag = Column(String(5), default="false")

    analyzed_at = Column(DateTime, default=datetime.utcnow)
    processing_ms = Column(Integer, nullable=True)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
