"""Pydantic schemas for Phase 3 Style Previews, Comparison, and Project Approval Gate."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

AspectRatio = Literal["1:1", "9:16", "16:9"]
ImageProviderId = Literal["mock", "cloudflare", "pollinations"]


class PreviewGenerateRequest(BaseModel):
    style_id: str = Field(..., min_length=1, max_length=80)
    subject: str = Field(..., min_length=1, max_length=1000)
    provider: ImageProviderId = "mock"
    aspect_ratio: AspectRatio = "1:1"
    force_regenerate: bool = False
    animate: bool = False


class PreviewCompareRequest(BaseModel):
    style_ids: list[str] = Field(..., min_length=2, max_length=6)
    subject: str = Field(..., min_length=1, max_length=1000)
    provider: ImageProviderId = "mock"
    aspect_ratio: AspectRatio = "1:1"
    force_regenerate: bool = False
    animate: bool = False


class PreviewResult(BaseModel):
    id: str
    cache_key: str
    style_id: str
    style_name: str
    category: str
    palette: list[str]
    texture_hint: str
    subject: str
    provider: str
    aspect_ratio: AspectRatio
    preview_type: Literal["image", "animation"]
    asset_id: str
    file_url: str
    image_url: str
    animation_url: Optional[str] = None
    seed: int
    cache_hit: bool
    rendered_prompt: str
    created_at: str


class PreviewCompareResponse(BaseModel):
    subject: str
    provider: str
    aspect_ratio: AspectRatio
    cache_hits: int
    fresh_generations: int
    previews: list[PreviewResult]


class ImageProviderInfo(BaseModel):
    id: str
    name: str
    cost_tier: str
    requires_key: bool
    configured: bool
    notes: str


class ProjectCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    prompt: str = Field(default="", max_length=4000)
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"


class ProjectStyleActionRequest(BaseModel):
    style_id: str = Field(..., min_length=1, max_length=80)


class ProjectOut(BaseModel):
    id: str
    title: str
    prompt: str
    aspect_ratio: str
    selected_style_id: Optional[str] = None
    selected_style_name: Optional[str] = None
    style_approved: bool
    style_approved_at: Optional[str] = None
    status: str
    created_at: str
    updated_at: str


class FinalGenerationGateResponse(BaseModel):
    allowed: bool
    project_id: str
    approved_style_id: str
    approved_style_name: str
    message: str
