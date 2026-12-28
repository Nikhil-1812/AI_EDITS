"""Shared Pydantic schemas for Phase 1 API endpoints."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ToolCheck(BaseModel):
    name: str
    installed: bool
    path: Optional[str] = None
    version: Optional[str] = None
    note: str = ""


class DiskSpaceInfo(BaseModel):
    drive: str
    total_gb: float
    free_gb: float
    low_space_warning: bool = False


class DatabaseStatus(BaseModel):
    ready: bool
    path: str
    table_counts: dict[str, int] = Field(default_factory=dict)


class ProviderSummary(BaseModel):
    id: str
    name: str
    kind: Literal["image", "video", "llm"]
    cost_tier: Literal[
        "free_local",
        "free_daily_quota",
        "free_rate_limited",
        "freemium_key_required",
        "trial_then_paid",
        "pay_as_you_go",
    ]
    requires_key: bool
    configured: bool
    is_default: bool = False
    notes: str = ""


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app_name: str
    environment: str
    python_version: str
    platform: str
    storage_dir: str
    database: DatabaseStatus
    tools: list[ToolCheck]
    disks: list[DiskSpaceInfo]
    providers: list[ProviderSummary]
    warnings: list[str] = Field(default_factory=list)
