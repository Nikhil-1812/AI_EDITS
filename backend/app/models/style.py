"""Pydantic schemas for the Phase 2 Style Library endpoints."""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

TextureHint = Literal[
    "clean",
    "grain",
    "halftone",
    "grid",
    "brush",
    "pixel",
    "paper",
    "glass",
    "neon",
    "clay",
    "sketch",
    "noir",
]


def _validate_palette(values: list[str]) -> list[str]:
    if not values:
        return ["#00d4ff", "#ff5c1a", "#0f172a"]
    cleaned: list[str] = []
    for color in values[:3]:
        c = color.strip()
        if not HEX_COLOR_RE.match(c):
            raise ValueError(f"Invalid hex color '{color}'. Use format #RRGGBB.")
        cleaned.append(c.lower())
    while len(cleaned) < 3:
        cleaned.append("#0f172a")
    return cleaned


def _validate_tags(values: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for tag in values:
        t = tag.strip().lower().replace(" ", "-")
        if t and t not in seen:
            seen.add(t)
            cleaned.append(t[:24])
    return cleaned[:10]


class ReferenceLink(BaseModel):
    platform: str
    label: str
    url: str


class StyleOut(BaseModel):
    id: str
    name: str
    description: str
    prompt_template: str
    negative_prompt: str
    category: str
    is_custom: bool
    is_favorite: bool
    palette: list[str]
    texture_hint: str
    tags: list[str]
    has_reference_video: bool = False
    reference_video_url: Optional[str] = None
    reference_links: list[ReferenceLink] = Field(default_factory=list)
    created_at: str
    updated_at: str


class StyleListResponse(BaseModel):
    total: int
    builtin_count: int
    custom_count: int
    favorite_count: int
    styles: list[StyleOut]


class CategoryCount(BaseModel):
    name: str
    count: int


class StyleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=60)
    description: str = Field(default="", max_length=320)
    prompt_template: str = Field(..., min_length=5, max_length=800)
    negative_prompt: str = Field(default="", max_length=400)
    category: str = Field(default="custom", min_length=2, max_length=32)
    palette: list[str] = Field(default_factory=lambda: ["#00d4ff", "#ff5c1a", "#0f172a"])
    texture_hint: TextureHint = "clean"
    tags: list[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        name = v.strip()
        if len(name) < 2:
            raise ValueError("Style name must be at least 2 characters.")
        return name

    @field_validator("category")
    @classmethod
    def clean_category(cls, v: str) -> str:
        return v.strip().lower() or "custom"

    @field_validator("palette")
    @classmethod
    def check_palette(cls, v: list[str]) -> list[str]:
        return _validate_palette(v)

    @field_validator("tags")
    @classmethod
    def check_tags(cls, v: list[str]) -> list[str]:
        return _validate_tags(v)


class StyleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=60)
    description: Optional[str] = Field(default=None, max_length=320)
    prompt_template: Optional[str] = Field(default=None, min_length=5, max_length=800)
    negative_prompt: Optional[str] = Field(default=None, max_length=400)
    category: Optional[str] = Field(default=None, min_length=2, max_length=32)
    palette: Optional[list[str]] = None
    texture_hint: Optional[TextureHint] = None
    tags: Optional[list[str]] = None
    is_favorite: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v is not None else None

    @field_validator("category")
    @classmethod
    def clean_category(cls, v: Optional[str]) -> Optional[str]:
        return v.strip().lower() if v is not None else None

    @field_validator("palette")
    @classmethod
    def check_palette(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        return _validate_palette(v) if v is not None else None

    @field_validator("tags")
    @classmethod
    def check_tags(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        return _validate_tags(v) if v is not None else None


class StyleDuplicateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=60)


class PreviewPromptRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=300)


class PreviewPromptResponse(BaseModel):
    style_id: str
    style_name: str
    subject: str
    rendered_prompt: str
    negative_prompt: str
