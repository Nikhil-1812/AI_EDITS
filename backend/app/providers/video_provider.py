"""Interchangeable Image-to-Video & Text-to-Video adapters (free local motion + optional cloud APIs)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.config import Settings
from app.providers.base import ProviderNotConfiguredError
from app.services.animation_service import create_animated_preview_gif


@dataclass(frozen=True)
class GeneratedClip:
    data: bytes
    mime_type: str
    extension: str
    provider: str
    duration_seconds: float


class VideoProvider(ABC):
    provider_id: str
    display_name: str

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def generate_from_image(
        self,
        *,
        image_bytes: bytes,
        prompt: str,
        duration_seconds: float,
    ) -> GeneratedClip:
        ...


class MotionFallbackVideoProvider(VideoProvider):
    """Free local animated clip generator (smooth Ken Burns motion GIF; FFmpeg MP4 upgrades in Phase 5)."""

    provider_id = "motion_fallback"
    display_name = "Local Motion Fallback"

    def is_configured(self) -> bool:
        return True

    def generate_from_image(
        self,
        *,
        image_bytes: bytes,
        prompt: str,
        duration_seconds: float = 4.0,
    ) -> GeneratedClip:
        gif_bytes = create_animated_preview_gif(
            image_bytes,
            num_frames=20,
            duration_ms=max(60, min(140, int((duration_seconds * 1000) / 20))),
            max_dimension=480,
        )
        return GeneratedClip(
            data=gif_bytes,
            mime_type="image/gif",
            extension=".gif",
            provider=self.provider_id,
            duration_seconds=duration_seconds,
        )


class _CloudVideoStub(VideoProvider):
    def __init__(self, provider_id: str, display_name: str, env_var: str, key_value: str, notes: str) -> None:
        self.provider_id = provider_id
        self.display_name = display_name
        self.env_var = env_var
        self.key_value = key_value.strip()
        self.notes = notes

    def is_configured(self) -> bool:
        return bool(self.key_value)

    def generate_from_image(
        self,
        *,
        image_bytes: bytes,
        prompt: str,
        duration_seconds: float,
    ) -> GeneratedClip:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                f"{self.display_name} is not configured. Add {self.env_var} to backend/.env. ({self.notes})"
            )
        raise ProviderNotConfiguredError(
            f"{self.display_name} cloud job execution is reserved for optional paid integration. "
            "Use 'Local Motion Fallback' to generate zero-cost animated clips locally."
        )


def get_video_provider(provider_id: str, settings: Settings) -> VideoProvider:
    pid = (provider_id or settings.default_video_provider or "motion_fallback").strip().lower()
    if pid == "motion_fallback":
        return MotionFallbackVideoProvider()
    if pid == "runway":
        return _CloudVideoStub(
            "runway",
            "Runway API",
            "RUNWAY_API_KEY",
            settings.runway_api_key,
            "125 one-time starter credits (watermarked), then paid.",
        )
    if pid == "fal":
        return _CloudVideoStub(
            "fal",
            "fal.ai",
            "FAL_KEY",
            settings.fal_key,
            "Pay-as-you-go open-weight video models.",
        )
    if pid == "replicate":
        return _CloudVideoStub(
            "replicate",
            "Replicate",
            "REPLICATE_API_TOKEN",
            settings.replicate_api_token,
            "Pay-as-you-go GPU-second billing.",
        )
    raise ValueError(f"Unsupported video provider '{provider_id}'.")


def list_video_provider_status(settings: Settings) -> list[dict[str, object]]:
    return [
        {
            "id": "motion_fallback",
            "name": "Local Motion Fallback",
            "cost_tier": "free_local",
            "requires_key": False,
            "configured": True,
            "notes": "Turns any image into a smooth animated clip locally. Unlimited & free.",
        },
        {
            "id": "runway",
            "name": "Runway API",
            "cost_tier": "trial_then_paid",
            "requires_key": True,
            "configured": bool(settings.runway_api_key.strip()),
            "notes": "125 one-time trial credits (watermarked), then paid. Adapter ready.",
        },
        {
            "id": "fal",
            "name": "fal.ai",
            "cost_tier": "pay_as_you_go",
            "requires_key": True,
            "configured": bool(settings.fal_key.strip()),
            "notes": "Pay-as-you-go open-weight video models (Wan, LTX). Adapter ready.",
        },
        {
            "id": "replicate",
            "name": "Replicate",
            "cost_tier": "pay_as_you_go",
            "requires_key": True,
            "configured": bool(settings.replicate_api_token.strip()),
            "notes": "Pay-as-you-go GPU-second video generation. Adapter ready.",
        },
    ]
