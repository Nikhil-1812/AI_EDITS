"""CPU-friendly automatic captions via faster-whisper + instant script-based SRT captions."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import PROJECT_ROOT, Settings
from app.core.database import get_connection
from app.models.editor import CaptionSegment
from app.services import generation_service

# Keep Hugging Face / Whisper model downloads OFF C:\ (8.7 GB free!)
os.environ.setdefault("HF_HOME", str(PROJECT_ROOT / ".cache" / "huggingface"))


def _format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3_600_000
    rem = ms_total % 3_600_000
    minutes = rem // 60_000
    rem %= 60_000
    secs = rem // 1000
    ms = rem % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def captions_to_srt(segments: list[CaptionSegment]) -> str:
    """Convert structured caption segments into standard SubRip (.srt) format."""
    blocks: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        start_ts = _format_srt_timestamp(seg.start_seconds)
        end_ts = _format_srt_timestamp(max(seg.end_seconds, seg.start_seconds + 0.3))
        blocks.append(f"{idx}\n{start_ts} --> {end_ts}\n{seg.text.strip()}\n")
    return "\n".join(blocks)


def replace_project_captions(
    db_path: Path, project_id: str, segments: list[CaptionSegment]
) -> list[CaptionSegment]:
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM captions WHERE project_id = ?", (project_id,))
        for idx, seg in enumerate(segments):
            cap_id = seg.id or f"cap-{uuid.uuid4().hex[:8]}"
            conn.execute(
                """
                INSERT INTO captions (id, project_id, segment_order, start_seconds, end_seconds, text, source)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cap_id,
                    project_id,
                    idx + 1,
                    float(seg.start_seconds),
                    float(max(seg.end_seconds, seg.start_seconds + 0.3)),
                    seg.text.strip(),
                    seg.source,
                ),
            )
        conn.commit()
    return get_project_captions(db_path, project_id)


def get_project_captions(db_path: Path, project_id: str) -> list[CaptionSegment]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM captions WHERE project_id = ? ORDER BY segment_order ASC",
            (project_id,),
        ).fetchall()
    return [
        CaptionSegment(
            id=str(row["id"]),
            segment_order=int(row["segment_order"]),
            start_seconds=float(row["start_seconds"]),
            end_seconds=float(row["end_seconds"]),
            text=str(row["text"]),
            source=str(row["source"]),
        )
        for row in rows
    ]


def build_captions_from_scenes(db_path: Path, project_id: str) -> list[CaptionSegment]:
    """Create crisp timed captions from scene narration text & durations (instant, offline)."""
    workspace = generation_service.get_workspace(db_path, project_id)
    segments: list[CaptionSegment] = []
    cursor = 0.0
    for scene in workspace.scenes:
        text = scene.narration_text.strip() or scene.title.strip()
        dur = max(1.5, float(scene.duration_seconds))
        words = text.split()
        # Split long lines into punchy 5-word creator-style caption chunks
        chunk_size = 5
        chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)] or [text]
        per_chunk = dur / len(chunks)
        for chunk in chunks:
            segments.append(
                CaptionSegment(
                    start_seconds=round(cursor, 2),
                    end_seconds=round(cursor + per_chunk, 2),
                    text=chunk,
                    source="script",
                )
            )
            cursor += per_chunk
    return replace_project_captions(db_path, project_id, segments)


def transcribe_audio_asset_with_whisper(
    settings: Settings,
    *,
    project_id: str,
    asset_id: str,
    model_size: str = "tiny",
    language: Optional[str] = None,
) -> list[CaptionSegment]:
    """Run faster-whisper on CPU (int8) to generate real speech-synced captions."""
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-untyped]
    except ImportError as exc:
        raise RuntimeError("faster-whisper is not installed inside backend/.venv.") from exc

    audio_path, _mime = generation_service.resolve_asset_file(settings, asset_id)
    cache_dir = PROJECT_ROOT / ".cache" / "huggingface"
    cache_dir.mkdir(parents=True, exist_ok=True)

    model = WhisperModel(
        model_size,
        device="cpu",
        compute_type="int8",
        download_root=str(cache_dir),
    )
    raw_segments, _info = model.transcribe(
        str(audio_path),
        language=language or None,
        vad_filter=True,
    )
    segments: list[CaptionSegment] = []
    for seg in raw_segments:
        txt = (seg.text or "").strip()
        if txt:
            segments.append(
                CaptionSegment(
                    start_seconds=round(float(seg.start), 2),
                    end_seconds=round(float(seg.end), 2),
                    text=txt,
                    source="whisper",
                )
            )
    return replace_project_captions(settings.db_path, project_id, segments)
