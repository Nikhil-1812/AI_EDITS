"""Interchangeable Script-to-Video LLM adapters (Local Template + Google Gemini API)."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import Settings
from app.providers.base import ProviderGenerationError, ProviderNotConfiguredError


@dataclass(frozen=True)
class ScriptSceneDraft:
    title: str
    narration_text: str
    visual_prompt: str
    duration_seconds: float


class LLMProvider(ABC):
    provider_id: str
    display_name: str

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def plan_scenes(
        self,
        *,
        idea: str,
        num_scenes: int,
        aspect_ratio: str,
    ) -> list[ScriptSceneDraft]:
        ...


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if p.strip()]
    return parts if parts else [text.strip()]


class MockLLMProvider(LLMProvider):
    """Offline beginner-friendly script planner that splits any idea into structured scenes."""

    provider_id = "mock"
    display_name = "Local Script Planner"

    def is_configured(self) -> bool:
        return True

    def plan_scenes(
        self,
        *,
        idea: str,
        num_scenes: int = 4,
        aspect_ratio: str = "9:16",
    ) -> list[ScriptSceneDraft]:
        clean = " ".join(idea.strip().split())
        count = max(2, min(8, num_scenes))
        framing = "vertical portrait framing" if aspect_ratio == "9:16" else "wide cinematic framing"
        templates = [
            (
                "Opening Hook",
                f"Everything changes the moment you discover {clean}.",
                f"dramatic establishing shot of {clean}, bold hook composition, {framing}",
                3.5,
            ),
            (
                "Set the Scene",
                f"Look closer at the details that make {clean} feel unforgettable.",
                f"close-up atmospheric detail shot exploring {clean}, moody directional lighting, {framing}",
                4.0,
            ),
            (
                "Rising Energy",
                f"Momentum builds as the story behind {clean} unfolds step by step.",
                f"dynamic mid-action perspective capturing movement around {clean}, high contrast depth, {framing}",
                4.0,
            ),
            (
                "Key Reveal",
                f"And that's the magic — {clean}, reimagined with unmistakable visual style.",
                f"hero centerpiece reveal of {clean}, crisp rim lighting, balanced editorial composition, {framing}",
                4.5,
            ),
            (
                "Turning Point",
                f"From a quiet idea to a frame that stops the scroll.",
                f"dramatic low-angle silhouette connected to {clean}, glowing atmosphere, {framing}",
                4.0,
            ),
            (
                "Atmospheric Detail",
                f"Every texture, shadow, and highlight adds depth to the world.",
                f"macro texture study inspired by {clean}, shallow depth of field, rich shadows, {framing}",
                3.5,
            ),
            (
                "Climax Moment",
                f"This is the peak frame where story and style collide.",
                f"sweeping climactic moment featuring {clean}, vivid visual contrast, {framing}",
                4.5,
            ),
            (
                "Closing Callout",
                f"Ready to make your own version of {clean}? Hit create and start experimenting.",
                f"clean minimalist outro frame echoing {clean}, generous breathing room for end text, {framing}",
                3.0,
            ),
        ]

        # If user wrote multiple lines/sentences, weave them straight into narration!
        sentences = _split_sentences(clean)
        scenes: list[ScriptSceneDraft] = []
        for idx in range(count):
            title, default_narration, visual, dur = templates[idx % len(templates)]
            narration = sentences[idx] if len(sentences) >= 2 and idx < len(sentences) else default_narration
            if idx == count - 1 and count >= 3 and len(sentences) < count:
                title, default_narration, visual, dur = templates[-1]
                narration = default_narration
            scenes.append(
                ScriptSceneDraft(
                    title=title,
                    narration_text=narration,
                    visual_prompt=visual,
                    duration_seconds=dur,
                )
            )
        return scenes


class GeminiLLMProvider(LLMProvider):
    """Google Gemini API script writer (free rate-limited tier via Google AI Studio)."""

    provider_id = "gemini"
    display_name = "Google Gemini API"
    model = "gemini-2.0-flash"

    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.gemini_api_key.strip()

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def plan_scenes(
        self,
        *,
        idea: str,
        num_scenes: int = 4,
        aspect_ratio: str = "9:16",
    ) -> list[ScriptSceneDraft]:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "Google Gemini API is not configured. Add GEMINI_API_KEY to backend/.env "
                "(free rate-limited tier from Google AI Studio)."
            )

        prompt = (
            f"Break this short video idea into exactly {num_scenes} engaging scenes "
            f"for a {aspect_ratio} video.\n"
            f"Idea: {idea}\n\n"
            "Respond ONLY with a JSON array. Each item must have keys: "
            '"title" (2-4 words), "narration_text" (1 concise voiceover sentence), '
            '"visual_prompt" (vivid visual description without art style keywords), '
            '"duration_seconds" (number between 3 and 6).'
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            f"?key={self.api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload)
        except Exception as exc:
            raise ProviderGenerationError(f"Could not reach Gemini API: {exc}") from exc

        if resp.status_code != 200:
            raise ProviderGenerationError(f"Gemini API returned HTTP {resp.status_code}.")

        try:
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if not isinstance(parsed, list) or not parsed:
                raise ValueError("Empty scene list.")
            scenes: list[ScriptSceneDraft] = []
            for i, item in enumerate(parsed[:num_scenes]):
                scenes.append(
                    ScriptSceneDraft(
                        title=str(item.get("title") or f"Scene {i + 1}")[:60],
                        narration_text=str(item.get("narration_text") or "").strip(),
                        visual_prompt=str(item.get("visual_prompt") or idea).strip(),
                        duration_seconds=max(2.0, min(10.0, float(item.get("duration_seconds") or 4.0))),
                    )
                )
            return scenes
        except Exception as exc:
            raise ProviderGenerationError(f"Could not parse Gemini scene response: {exc}") from exc


def get_llm_provider(provider_id: str, settings: Settings) -> LLMProvider:
    pid = (provider_id or settings.default_llm_provider or "mock").strip().lower()
    if pid == "mock":
        return MockLLMProvider()
    if pid == "gemini":
        return GeminiLLMProvider(settings)
    raise ValueError(f"Unsupported script LLM provider '{provider_id}'.")


def list_llm_provider_status(settings: Settings) -> list[dict[str, object]]:
    return [
        {
            "id": "mock",
            "name": "Local Script Planner",
            "cost_tier": "free_local",
            "requires_key": False,
            "configured": True,
            "notes": "Splits any idea into structured scenes offline. Unlimited & free.",
        },
        {
            "id": "gemini",
            "name": "Google Gemini API",
            "cost_tier": "free_rate_limited",
            "requires_key": True,
            "configured": bool(settings.gemini_api_key.strip()),
            "notes": "Free rate-limited tier from Google AI Studio for smarter scripts.",
        },
    ]
