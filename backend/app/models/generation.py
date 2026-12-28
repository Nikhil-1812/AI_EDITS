"""Pydantic schemas for Phase 4 AI Generation (Text-to-Image, Script-to-Video, Scenes, Motion Clips)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.models.preview import AspectRatio, ImageProviderId, ProjectOut

LLMProviderId = Literal["mock", "gemini"]
VideoProviderId = Literal["motion_fallback", "runway", "fal", "replicate"]


class ProviderOption(BaseModel):
    id: str
    name: str
    cost_tier: str
    requires_key: bool
    configured: bool
    notes: str


class GenerationProvidersResponse(BaseModel):
    image: list[ProviderOption]
    video: list[ProviderOption]
    llm: list[ProviderOption]


class TextToImageRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)
    style_id: Optional[str] = None
    provider: ImageProviderId = "mock"
    aspect_ratio: AspectRatio = "9:16"
    project_id: Optional[str] = None


class GeneratedAssetOut(BaseModel):
    id: str
    asset_type: str
    storage_zone: str
    file_url: str
    mime_type: str
    provider: str
    is_immutable: bool
    prompt: str = ""
    style_name: Optional[str] = None
    created_at: str


class ScriptPlanRequest(BaseModel):
    idea: str = Field(..., min_length=1, max_length=4000)
    num_scenes: int = Field(default=4, ge=2, le=8)
    llm_provider: LLMProviderId = "mock"
    replace_existing: bool = True


class SceneCreateRequest(BaseModel):
    title: str = Field(default="New Scene", min_length=1, max_length=100)
    narration_text: str = Field(default="", max_length=1500)
    visual_prompt: str = Field(..., min_length=1, max_length=2000)
    duration_seconds: float = Field(default=4.0, ge=1.5, le=30.0)


class SceneUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    narration_text: Optional[str] = Field(default=None, max_length=1500)
    visual_prompt: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    duration_seconds: Optional[float] = Field(default=None, ge=1.5, le=30.0)


class SceneOut(BaseModel):
    id: str
    project_id: str
    scene_order: int
    title: str
    narration_text: str
    visual_prompt: str
    duration_seconds: float
    image_asset_id: Optional[str] = None
    image_url: Optional[str] = None
    video_asset_id: Optional[str] = None
    video_url: Optional[str] = None
    audio_asset_id: Optional[str] = None
    status: str
    created_at: str
    updated_at: str


class SceneGenerateImageRequest(BaseModel):
    provider: ImageProviderId = "mock"
    aspect_ratio: Optional[AspectRatio] = None


class SceneGenerateVideoRequest(BaseModel):
    video_provider: VideoProviderId = "motion_fallback"
    image_provider: ImageProviderId = "mock"


class BatchGenerateRequest(BaseModel):
    image_provider: ImageProviderId = "mock"
    video_provider: VideoProviderId = "motion_fallback"
    regenerate_existing: bool = False


class ProjectWorkspaceResponse(BaseModel):
    project: ProjectOut
    scenes: list[SceneOut]
    total_duration_seconds: float
