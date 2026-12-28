"""Factory returning configured image provider adapters by ID."""

from __future__ import annotations

from app.core.config import Settings
from app.providers.base import ImageProvider
from app.providers.cloudflare_image import CloudflareImageProvider
from app.providers.mock_image import MockImageProvider
from app.providers.pollinations_image import PollinationsImageProvider


def get_image_provider(provider_id: str, settings: Settings) -> ImageProvider:
    pid = (provider_id or settings.default_image_provider or "mock").strip().lower()
    if pid == "mock":
        return MockImageProvider()
    if pid == "cloudflare":
        return CloudflareImageProvider(settings)
    if pid == "pollinations":
        return PollinationsImageProvider(settings)
    raise ValueError(f"Unsupported image provider '{provider_id}'.")


def list_image_provider_status(settings: Settings) -> list[dict[str, object]]:
    """Return UI-friendly metadata for image providers available in Style Previews."""
    providers = [
        (
            MockImageProvider(),
            "free_local",
            False,
            "Instant stylized preview cards generated locally on CPU. Zero cost, no key needed.",
        ),
        (
            CloudflareImageProvider(settings),
            "free_daily_quota",
            True,
            "10,000 free Neurons/day (~230 FLUX.1 schnell previews/day). No credit card required.",
        ),
        (
            PollinationsImageProvider(settings),
            "freemium_key_required",
            True,
            "Requires a free account API key; uses starter/reward credits for basic models.",
        ),
    ]
    return [
        {
            "id": p.provider_id,
            "name": p.display_name,
            "cost_tier": tier,
            "requires_key": requires_key,
            "configured": p.is_configured(),
            "notes": notes,
        }
        for p, tier, requires_key, notes in providers
    ]
