"""Provider registry reporting available AI adapters without exposing secrets."""

from __future__ import annotations

from app.core.config import Settings
from app.models.schemas import ProviderSummary


def list_providers(settings: Settings) -> list[ProviderSummary]:
    """Return metadata about supported image, video, and LLM adapters."""
    return [
        # Image providers
        ProviderSummary(
            id="mock",
            name="Local Mock Provider",
            kind="image",
            cost_tier="free_local",
            requires_key=False,
            configured=True,
            is_default=settings.default_image_provider == "mock",
            notes="Generates local placeholder cards with Pillow so you can test everything for free.",
        ),
        ProviderSummary(
            id="cloudflare",
            name="Cloudflare Workers AI",
            kind="image",
            cost_tier="free_daily_quota",
            requires_key=True,
            configured=bool(settings.cloudflare_account_id and settings.cloudflare_api_token),
            is_default=settings.default_image_provider == "cloudflare",
            notes="10,000 free Neurons/day (~230 small FLUX.1 schnell images/day). No credit card.",
        ),
        ProviderSummary(
            id="gemini",
            name="Google Gemini API (AI Studio)",
            kind="image",
            cost_tier="free_rate_limited",
            requires_key=True,
            configured=bool(settings.gemini_api_key),
            is_default=settings.default_image_provider == "gemini",
            notes="Free rate-limited tier for prototyping; check RPM/RPD limits and data policy.",
        ),
        ProviderSummary(
            id="pollinations",
            name="Pollinations.ai",
            kind="image",
            cost_tier="freemium_key_required",
            requires_key=True,
            configured=bool(settings.pollinations_api_key),
            is_default=settings.default_image_provider == "pollinations",
            notes="Requires an account API key; starter/reward credits for basic models.",
        ),
        # Video providers
        ProviderSummary(
            id="motion_fallback",
            name="FFmpeg + HyperFrames Motion",
            kind="video",
            cost_tier="free_local",
            requires_key=False,
            configured=True,
            is_default=settings.default_video_provider == "motion_fallback",
            notes="Animates AI images with smooth pan/zoom, transitions, and motion graphics locally.",
        ),
        ProviderSummary(
            id="runway",
            name="Runway API",
            kind="video",
            cost_tier="trial_then_paid",
            requires_key=True,
            configured=bool(settings.runway_api_key),
            is_default=settings.default_video_provider == "runway",
            notes="125 one-time starter credits (watermarked), then paid. Download URLs expire in 24-48h.",
        ),
        ProviderSummary(
            id="fal",
            name="fal.ai",
            kind="video",
            cost_tier="pay_as_you_go",
            requires_key=True,
            configured=bool(settings.fal_key),
            is_default=settings.default_video_provider == "fal",
            notes="Pay-as-you-go open-weight video models (Wan, LTX, etc.).",
        ),
        ProviderSummary(
            id="replicate",
            name="Replicate",
            kind="video",
            cost_tier="pay_as_you_go",
            requires_key=True,
            configured=bool(settings.replicate_api_token),
            is_default=settings.default_video_provider == "replicate",
            notes="Pay-as-you-go open-weight video models billed per GPU second.",
        ),
        # LLM (Script-to-Video) providers
        ProviderSummary(
            id="mock",
            name="Local Script Template",
            kind="llm",
            cost_tier="free_local",
            requires_key=False,
            configured=True,
            is_default=settings.default_llm_provider == "mock",
            notes="Splits your idea into sample scenes offline for testing.",
        ),
        ProviderSummary(
            id="gemini",
            name="Google Gemini (Script Writer)",
            kind="llm",
            cost_tier="free_rate_limited",
            requires_key=True,
            configured=bool(settings.gemini_api_key),
            is_default=settings.default_llm_provider == "gemini",
            notes="Turns short ideas into structured scene-by-scene video scripts.",
        ),
    ]
