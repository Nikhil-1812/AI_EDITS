"""Pydantic schemas for Phase 6 MP4 Export Engine & background render jobs."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.models.editor import TargetResolution, TransitionType


class ExportStartRequest(BaseModel):
    resolution: Optional[TargetResolution] = None
    transition_type: Optional[TransitionType] = None
    burn_captions: Optional[bool] = None
    include_title: bool = True
    fps: int = Field(default=30, ge=24, le=60)


class ExportJobOut(BaseModel):
    id: str
    project_id: Optional[str] = None
    job_type: str
    status: Literal["queued", "running", "completed", "failed"]
    progress: int
    message: str
    error_detail: Optional[str] = None
    asset_id: Optional[str] = None
    download_url: Optional[str] = None
    resolution: Optional[str] = None
    created_at: str
    updated_at: str


class ExportHistoryItem(BaseModel):
    asset_id: str
    project_id: Optional[str] = None
    project_title: Optional[str] = None
    original_filename: str
    file_url: str
    download_url: str
    size_bytes: int
    resolution: str
    video_codec: str
    audio_codec: str
    duration_seconds: Optional[float] = None
    created_at: str
