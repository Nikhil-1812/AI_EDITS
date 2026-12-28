"""Pydantic schemas for Phase 5 Editing (Edge TTS, Whisper Captions, Audio/SFX, HyperFrames, Timeline)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

TargetResolution = Literal["1080x1920", "1920x1080"]
TransitionType = Literal["fade", "dissolve", "wipeleft", "slideup", "cut"]
CaptionStyle = Literal["bold_pop", "clean_bottom", "editorial_bar"]


class VoiceOption(BaseModel):
    id: str
    name: str
    locale: str
    gender: str
    vibe: str


class VoiceoverRequest(BaseModel):
    scene_id: Optional[str] = None  # None = generate for every scene in the project
    voice: str = "en-US-AndrewNeural"
    rate: str = "+0%"
    pitch: str = "+0Hz"


class CaptionSegment(BaseModel):
    id: Optional[str] = None
    segment_order: int = 0
    start_seconds: float = Field(..., ge=0.0)
    end_seconds: float = Field(..., gt=0.0)
    text: str = Field(..., min_length=1, max_length=300)
    source: str = "script"


class CaptionsUpdateRequest(BaseModel):
    segments: list[CaptionSegment]


class WhisperTranscribeRequest(BaseModel):
    asset_id: str
    model_size: Literal["tiny", "base", "small"] = "tiny"
    language: Optional[str] = None


class SfxCue(BaseModel):
    id: str
    asset_id: str
    label: str
    start_seconds: float = Field(..., ge=0.0)
    volume: float = Field(default=0.7, ge=0.0, le=1.5)


class TimelineOut(BaseModel):
    project_id: str
    target_resolution: TargetResolution
    transition_type: TransitionType
    transition_duration: float
    animated_title: str
    lower_third_text: str
    caption_enabled: bool
    caption_style: CaptionStyle
    music_asset_id: Optional[str] = None
    music_volume: float
    sfx_cues: list[SfxCue] = Field(default_factory=list)
    voice_name: str
    updated_at: Optional[str] = None


class TimelineUpdateRequest(BaseModel):
    target_resolution: Optional[TargetResolution] = None
    transition_type: Optional[TransitionType] = None
    transition_duration: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    animated_title: Optional[str] = Field(default=None, max_length=100)
    lower_third_text: Optional[str] = Field(default=None, max_length=120)
    caption_enabled: Optional[bool] = None
    caption_style: Optional[CaptionStyle] = None
    music_asset_id: Optional[str] = None
    music_volume: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    sfx_cues: Optional[list[SfxCue]] = None
    voice_name: Optional[str] = None


class AudioAssetOut(BaseModel):
    id: str
    asset_type: str
    original_filename: str
    file_url: str
    size_bytes: int
    provider: str
    created_at: str


class HyperFramesResult(BaseModel):
    project_id: str
    composition_dir: str
    html_path: str
    hyperframes_cli_found: bool
    ffmpeg_found: bool
    render_command: str
    message: str
