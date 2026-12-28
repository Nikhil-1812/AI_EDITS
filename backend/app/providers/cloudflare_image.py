"""Cloudflare Workers AI image adapter (FLUX.1 schnell, 10,000 free Neurons/day)."""

from __future__ import annotations

import base64

import httpx

from app.core.config import Settings
from app.providers.base import (
    GeneratedImage,
    ImageGenerationRequest,
    ImageProvider,
    ProviderGenerationError,
    ProviderNotConfiguredError,
)


class CloudflareImageProvider(ImageProvider):
    provider_id = "cloudflare"
    display_name = "Cloudflare Workers AI"
    model = "@cf/black-forest-labs/flux-1-schnell"

    def __init__(self, settings: Settings) -> None:
        self.account_id = settings.cloudflare_account_id.strip()
        self.api_token = settings.cloudflare_api_token.strip()

    def is_configured(self) -> bool:
        return bool(self.account_id and self.api_token)

    def generate_image(self, request: ImageGenerationRequest) -> GeneratedImage:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "Cloudflare Workers AI is not configured yet. Add CLOUDFLARE_ACCOUNT_ID and "
                "CLOUDFLARE_API_TOKEN to backend/.env (free tier, no credit card)."
            )

        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"
        headers = {"Authorization": f"Bearer {self.api_token}"}
        payload = {
            "prompt": request.prompt,
            "num_steps": 4,
            "seed": request.seed,
        }

        try:
            with httpx.Client(timeout=45.0) as client:
                response = client.post(url, headers=headers, json=payload)
        except Exception as exc:
            raise ProviderGenerationError(f"Could not reach Cloudflare Workers AI: {exc}") from exc

        if response.status_code != 200:
            raise ProviderGenerationError(
                f"Cloudflare Workers AI returned HTTP {response.status_code}."
            )

        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            body = response.json()
            encoded = body.get("result", {}).get("image")
            if not encoded:
                raise ProviderGenerationError("Cloudflare response did not contain image data.")
            data = base64.b64decode(encoded)
            mime_type = "image/jpeg" if data[:3] == b"\xff\xd8\xff" else "image/png"
            ext = ".jpg" if mime_type == "image/jpeg" else ".png"
        else:
            data = response.content
            mime_type = content_type.split(";")[0].strip() or "image/png"
            ext = ".jpg" if "jpeg" in mime_type else ".png"

        return GeneratedImage(
            data=data,
            mime_type=mime_type,
            extension=ext,
            provider=self.provider_id,
            seed=request.seed,
            width=request.width,
            height=request.height,
        )
