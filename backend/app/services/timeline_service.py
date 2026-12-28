"""Timeline persistence helper for transitions, animated text, music, SFX, and caption settings."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.database import get_connection
from app.models.editor import SfxCue, TimelineOut, TimelineUpdateRequest
from app.services import project_service


def get_timeline(db_path: Path, project_id: str) -> TimelineOut:
    project = project_service.get_project(db_path, project_id)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM timelines WHERE project_id = ?", (project_id,)
        ).fetchone()

    if not row:
        default_res = "1920x1080" if project.aspect_ratio == "16:9" else "1080x1920"
        return TimelineOut(
            project_id=project_id,
            target_resolution=default_res,  # type: ignore[arg-type]
            transition_type="fade",
            transition_duration=0.4,
            animated_title=project.title,
            lower_third_text=project.selected_style_name or "",
            caption_enabled=True,
            caption_style="bold_pop",
            music_asset_id=None,
            music_volume=0.18,
            sfx_cues=[],
            voice_name="en-US-AndrewNeural",
            updated_at=None,
        )

    try:
        sfx_raw = json.loads(row["sfx_cues_json"] or "[]")
        sfx_cues = [SfxCue(**c) for c in sfx_raw]
    except Exception:
        sfx_cues = []

    return TimelineOut(
        project_id=str(row["project_id"]),
        target_resolution=str(row["target_resolution"]),  # type: ignore[arg-type]
        transition_type=str(row["transition_type"]),  # type: ignore[arg-type]
        transition_duration=float(row["transition_duration"]),
        animated_title=str(row["animated_title"]),
        lower_third_text=str(row["lower_third_text"]),
        caption_enabled=bool(row["caption_enabled"]),
        caption_style=str(row["caption_style"]),  # type: ignore[arg-type]
        music_asset_id=row["music_asset_id"],
        music_volume=float(row["music_volume"]),
        sfx_cues=sfx_cues,
        voice_name=str(row["voice_name"]),
        updated_at=str(row["updated_at"]),
    )


def save_timeline(db_path: Path, project_id: str, payload: TimelineUpdateRequest) -> TimelineOut:
    current = get_timeline(db_path, project_id)
    merged = current.model_dump()
    for key, val in payload.model_dump(exclude_unset=True).items():
        merged[key] = val

    sfx_json = json.dumps(
        [c.model_dump() if isinstance(c, SfxCue) else c for c in merged["sfx_cues"]]
    )
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO timelines (
                project_id, target_resolution, transition_type, transition_duration,
                animated_title, lower_third_text, caption_enabled, caption_style,
                music_asset_id, music_volume, sfx_cues_json, voice_name, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(project_id) DO UPDATE SET
                target_resolution = excluded.target_resolution,
                transition_type = excluded.transition_type,
                transition_duration = excluded.transition_duration,
                animated_title = excluded.animated_title,
                lower_third_text = excluded.lower_third_text,
                caption_enabled = excluded.caption_enabled,
                caption_style = excluded.caption_style,
                music_asset_id = excluded.music_asset_id,
                music_volume = excluded.music_volume,
                sfx_cues_json = excluded.sfx_cues_json,
                voice_name = excluded.voice_name,
                updated_at = datetime('now')
            """,
            (
                project_id,
                merged["target_resolution"],
                merged["transition_type"],
                float(merged["transition_duration"]),
                merged["animated_title"],
                merged["lower_third_text"],
                1 if merged["caption_enabled"] else 0,
                merged["caption_style"],
                merged["music_asset_id"],
                float(merged["music_volume"]),
                sfx_json,
                merged["voice_name"],
            ),
        )
        conn.commit()
    return get_timeline(db_path, project_id)
