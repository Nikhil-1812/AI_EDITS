"""Application settings loaded from environment variables (backend/.env)."""

from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed configuration for AI Video Studio.

    All secrets come from environment variables or `backend/.env` and are
    never hardcoded in source code.
    """

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Video Studio"
    app_env: str = "development"

    storage_dir: Path = PROJECT_ROOT / "storage"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    ffmpeg_path: str = ""
    ffprobe_path: str = ""

    default_image_provider: str = "mock"
    default_video_provider: str = "motion_fallback"
    default_llm_provider: str = "mock"

    # Optional cloud API keys (blank by default; never expose via API responses)
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    gemini_api_key: str = ""
    pollinations_api_key: str = ""
    runway_api_key: str = ""
    fal_key: str = ""
    replicate_api_token: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def originals_dir(self) -> Path:
        return self.storage_dir / "originals"

    @property
    def cache_dir(self) -> Path:
        return self.storage_dir / "cache"

    @property
    def style_previews_dir(self) -> Path:
        return self.cache_dir / "style_previews"

    @property
    def working_dir(self) -> Path:
        return self.storage_dir / "working"

    @property
    def exports_dir(self) -> Path:
        return self.storage_dir / "exports"

    @property
    def db_path(self) -> Path:
        return self.storage_dir / "ai_studio.db"

    def ensure_storage_dirs(self) -> None:
        """Create all required storage folders if they do not exist yet."""
        for folder in (
            self.storage_dir,
            self.originals_dir,
            self.cache_dir,
            self.style_previews_dir,
            self.working_dir,
            self.exports_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)

    def resolve_binary(self, name: str, explicit_path: str = "") -> Optional[Path]:
        """Find a tool binary (e.g. ffmpeg) via .env, system PATH, or E:\\tools."""
        if explicit_path:
            candidate = Path(explicit_path)
            if candidate.is_file():
                return candidate

        found = shutil.which(name)
        if found:
            return Path(found)

        # Common portable install locations to keep C:\ free
        portable_candidates = (
            Path(rf"E:\tools\ffmpeg\bin\{name}.exe"),
            Path(rf"F:\tools\ffmpeg\bin\{name}.exe"),
            Path(rf"C:\ffmpeg\bin\{name}.exe"),
        )
        for candidate in portable_candidates:
            if candidate.is_file():
                return candidate

        return None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
