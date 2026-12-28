"""Common interface for interchangeable AI image generation adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class ImageGenerationRequest:
    prompt: str
    negative_prompt: str
    width: int
    height: int
    seed: int
    style_name: str
    subject: str
    category: str = "general"
    palette: tuple[str, str, str] = ("#00d4ff", "#ff5c1a", "#0e0e14")
    texture_hint: str = "clean"


@dataclass(frozen=True)
class GeneratedImage:
    data: bytes
    mime_type: str
    extension: str
    provider: str
    seed: int
    width: int
    height: int


class ProviderNotConfiguredError(Exception):
    """Raised when a user selects a cloud provider whose API key is not configured."""


class ProviderGenerationError(Exception):
    """Raised when a cloud provider API call fails."""


class ImageProvider(ABC):
    """Base contract implemented by every image generation adapter."""

    provider_id: str
    display_name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if this provider can be called right now."""

    @abstractmethod
    def generate_image(self, request: ImageGenerationRequest) -> GeneratedImage:
        """Generate an image and return raw encoded bytes."""
