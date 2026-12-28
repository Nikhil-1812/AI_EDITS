"""Pollinations.ai image adapter (freemium; requires free account API key)."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.providers.base import (
    GeneratedImage,
    ImageGenerationRequest,
    ImageProvider,
    ProviderGenerationError,
    ProviderNotConfiguredError,
)


class PollinationsImageProvider(ImageProvider):
    provider_id = "pollinations"
    display_name = "Pollinations.ai"

    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.pollinations_api_key.strip()

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate_image(self, request: ImageGenerationRequest) -> GeneratedImage:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "Pollinations.ai requires an API key. Add POLLINATIONS_API_KEY to backend/.env."
            )

        encoded_prompt = quote(request.prompt, safe="")
        url = (
            f"https://gen.pollinations.ai/image/{encoded_prompt}"
            f"?width={request.width}&height={request.height}&seed={request.seed}&nologo=true"
        )
        headers = {"Authorization": f"Bearer {self.api_key}"}

        try:
            with httpx.Client(timeout=45.0, follow_redirects=True) as client:
                response = client.get(url, headers=headers)
        except Exception as exc:
            raise ProviderGenerationError(f"Could not reach Pollinations.ai: {exc}") from exc

        if response.status_code != 200 or not response.content:
            raise ProviderGenerationError(
                f"Pollinations.ai returned HTTP {response.status_code}."
            )

        mime_type = response.headers.get("content-type", "image/jpeg").split(";")[0].strip()
        ext = ".png" if "png" in mime_type else ".jpg"
        return GeneratedImage(
            data=response.content,
            mime_type=mime_type,
            extension=ext,
            provider=self.provider_id,
            seed=request.seed,
            width=request.width,
            height=request.height,
        )
