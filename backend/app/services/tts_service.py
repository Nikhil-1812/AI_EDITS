"""Edge TTS wrapper — free neural voiceovers (zero GPU, works on Windows Python 3.13)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from app.core.config import Settings
from app.core.database import get_connection
from app.core.file_store import FileStore
from app.models.editor import AudioAssetOut, VoiceOption
from app.services import generation_service, project_service

CURATED_VOICES: list[VoiceOption] = [
    VoiceOption(id="en-US-AndrewNeural", name="Andrew (Creator)", locale="en-US", gender="Male", vibe="Confident, modern YouTube narrator"),
    VoiceOption(id="en-US-AriaNeural", name="Aria (Expressive)", locale="en-US", gender="Female", vibe="Energetic, engaging storyteller"),
    VoiceOption(id="en-US-ChristopherNeural", name="Christopher (Deep)", locale="en-US", gender="Male", vibe="Cinematic, documentary tone"),
    VoiceOption(id="en-US-JennyNeural", name="Jenny (Warm)", locale="en-US", gender="Female", vibe="Clear explainer & tutorial voice"),
    VoiceOption(id="en-IN-PrabhatNeural", name="Prabhat (Indian EN)", locale="en-IN", gender="Male", vibe="Crisp, natural Indian English"),
    VoiceOption(id="en-IN-NeerjaNeural", name="Neerja (Indian EN)", locale="en-IN", gender="Female", vibe="Friendly, bright Indian English"),
    VoiceOption(id="en-GB-RyanNeural", name="Ryan (British)", locale="en-GB", gender="Male", vibe="Polished editorial narrator"),
]


class TTSUnavailableError(Exception):
    """Raised when edge-tts is not installed or fails to synthesize audio."""


async def _synthesize_bytes_async(text: str, voice: str, rate: str, pitch: str) -> bytes:
    import edge_tts  # type: ignore[import-untyped]

    communicate = edge_tts.Communicate(text=text.strip(), voice=voice, rate=rate, pitch=pitch)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            chunks.append(chunk["data"])
    audio = b"".join(chunks)
    if not audio:
        raise TTSUnavailableError("Edge TTS returned empty audio.")
    return audio


def synthesize_voiceover_bytes(
    text: str,
    *,
    voice: str = "en-US-AndrewNeural",
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> bytes:
    """Synthesize spoken MP3 bytes from text using Microsoft Edge neural voices."""
    if not text.strip():
        raise ValueError("Voiceover text cannot be empty.")
    try:
        import edge_tts  # noqa: F401
    except ImportError as exc:
        raise TTSUnavailableError("edge-tts is not installed inside backend/.venv.") from exc

    try:
        return asyncio.run(_synthesize_bytes_async(text, voice, rate, pitch))
    except Exception as exc:
        raise TTSUnavailableError(f"Edge TTS failed (check internet connection): {exc}") from exc


def generate_project_voiceovers(
    settings: Settings,
    *,
    project_id: str,
    scene_id: Optional[str] = None,
    voice: str = "en-US-AndrewNeural",
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> list[AudioAssetOut]:
    """Generate immutable MP3 voiceovers for one scene or all scenes in a project."""
    project_service.get_project(settings.db_path, project_id)
    workspace = generation_service.get_workspace(settings.db_path, project_id)
    targets = [s for s in workspace.scenes if (not scene_id or s.id == scene_id)]
    if not targets:
        raise ValueError("No matching scenes found to narrate.")

    file_store = FileStore(settings)
    created: list[AudioAssetOut] = []

    for scene in targets:
        text = scene.narration_text.strip() or scene.title.strip()
        if not text:
            continue
        mp3_bytes = synthesize_voiceover_bytes(text, voice=voice, rate=rate, pitch=pitch)
        stored = file_store.save_original_bytes(f"vo_{scene.id}.mp3", mp3_bytes)
        asset = generation_service._record_asset(
            settings.db_path,
            asset_id=stored.asset_id,
            project_id=project_id,
            asset_type="voiceover_audio",
            storage_zone="originals",
            file_path=stored.path,
            original_filename=stored.original_filename,
            mime_type="audio/mpeg",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            provider="edge_tts",
            is_immutable=True,
            metadata={"scene_id": scene.id, "voice": voice, "rate": rate, "text": text},
        )
        with get_connection(settings.db_path) as conn:
            conn.execute(
                "UPDATE scenes SET audio_asset_id = ?, updated_at = datetime('now') WHERE id = ? AND project_id = ?",
                (asset.id, scene.id, project_id),
            )
            conn.commit()
        created.append(
            AudioAssetOut(
                id=asset.id,
                asset_type=asset.asset_type,
                original_filename=stored.original_filename,
                file_url=asset.file_url,
                size_bytes=stored.size_bytes,
                provider="edge_tts",
                created_at=asset.created_at,
            )
        )
    return created


def list_project_audio_assets(db_path: Path, project_id: str) -> list[AudioAssetOut]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE project_id = ? AND asset_type IN ('voiceover_audio', 'background_music', 'sfx_audio')
            ORDER BY created_at DESC
            """,
            (project_id,),
        ).fetchall()
    return [
        AudioAssetOut(
            id=str(row["id"]),
            asset_type=str(row["asset_type"]),
            original_filename=str(row["original_filename"]),
            file_url=generation_service.asset_url(str(row["id"])),
            size_bytes=int(row["size_bytes"]),
            provider=str(row["provider"]),
            created_at=str(row["created_at"]),
        )
        for row in rows
        if Path(row["file_path"]).is_file()
    ]
