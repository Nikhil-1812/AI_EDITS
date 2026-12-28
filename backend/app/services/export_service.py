"""Background-friendly MP4 Export Engine combining scenes, transitions, voiceovers, music, SFX, captions & title."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import Settings
from app.core.database import get_connection
from app.core.file_store import FileStore
from app.models.editor import TargetResolution, TransitionType
from app.models.export import ExportHistoryItem, ExportJobOut
from app.services import (
    ffmpeg_service,
    generation_service,
    project_service,
    timeline_service,
    whisper_service,
)


def _update_job(
    db_path: Path,
    job_id: str,
    *,
    status: Optional[str] = None,
    progress: Optional[int] = None,
    message: Optional[str] = None,
    error_detail: Optional[str] = None,
    result: Optional[dict] = None,
) -> None:
    fields: list[str] = []
    params: list[object] = []
    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if progress is not None:
        fields.append("progress = ?")
        params.append(int(max(0, min(100, progress))))
    if message is not None:
        fields.append("message = ?")
        params.append(message)
    if error_detail is not None:
        fields.append("error_detail = ?")
        params.append(error_detail)
    if result is not None:
        fields.append("result_json = ?")
        params.append(json.dumps(result))
    fields.append("updated_at = datetime('now')")
    params.append(job_id)

    with get_connection(db_path) as conn:
        conn.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()


def create_export_job(
    settings: Settings,
    *,
    project_id: str,
    resolution: Optional[TargetResolution] = None,
) -> ExportJobOut:
    """Validate approved style + FFmpeg presence, then enqueue a tracked render job."""
    project_service.assert_style_approved(settings.db_path, project_id)
    ffmpeg_service.require_ffmpeg(settings)

    workspace = generation_service.get_workspace(settings.db_path, project_id)
    if not workspace.scenes:
        raise ValueError("This project has no scenes yet. Plan scenes in Generator first.")

    timeline = timeline_service.get_timeline(settings.db_path, project_id)
    target_res = resolution or timeline.target_resolution
    job_id = f"exp-{uuid.uuid4().hex[:10]}"

    with get_connection(settings.db_path) as conn:
        conn.execute(
            """
            INSERT INTO jobs (id, project_id, job_type, status, progress, message, result_json)
            VALUES (?, ?, 'mp4_export', 'queued', 0, 'Queued for MP4 export...', ?)
            """,
            (job_id, project_id, json.dumps({"resolution": target_res})),
        )
        conn.commit()
    return get_export_job(settings.db_path, job_id)


def get_export_job(db_path: Path, job_id: str) -> ExportJobOut:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise FileNotFoundError(f"Export job '{job_id}' not found.")
    try:
        res = json.loads(row["result_json"] or "{}")
    except Exception:
        res = {}
    asset_id = res.get("asset_id")
    return ExportJobOut(
        id=str(row["id"]),
        project_id=row["project_id"],
        job_type=str(row["job_type"]),
        status=str(row["status"]),  # type: ignore[arg-type]
        progress=int(row["progress"]),
        message=str(row["message"]),
        error_detail=row["error_detail"],
        asset_id=asset_id,
        download_url=f"/api/export/download/{asset_id}" if asset_id else None,
        resolution=res.get("resolution"),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def run_export_job(
    settings: Settings,
    *,
    job_id: str,
    project_id: str,
    resolution: Optional[TargetResolution] = None,
    transition_type: Optional[TransitionType] = None,
    burn_captions: Optional[bool] = None,
    include_title: bool = True,
    fps: int = 30,
) -> ExportJobOut:
    """Execute the full FFmpeg render pipeline safely inside storage/working -> storage/exports."""
    try:
        _update_job(
            settings.db_path,
            job_id,
            status="running",
            progress=10,
            message="Loading project scenes, style & timeline...",
        )

        workspace = generation_service.get_workspace(settings.db_path, project_id)
        timeline = timeline_service.get_timeline(settings.db_path, project_id)
        target_res: TargetResolution = resolution or timeline.target_resolution
        trans_type: TransitionType = transition_type or timeline.transition_type
        use_captions = timeline.caption_enabled if burn_captions is None else burn_captions

        job_work_dir = settings.working_dir / f"render_{job_id}"
        job_work_dir.mkdir(parents=True, exist_ok=True)

        clip_paths: list[Path] = []
        clip_durations: list[float] = []
        voiceover_tracks: list[tuple[Path, float]] = []

        total_scenes = len(workspace.scenes)
        cursor_s = 0.0

        for idx, scene in enumerate(workspace.scenes):
            pct = 15 + int(45 * (idx / max(1, total_scenes)))
            _update_job(
                settings.db_path,
                job_id,
                progress=pct,
                message=f"Rendering scene {idx + 1} of {total_scenes} ({target_res})...",
            )

            # Generate immutable base image automatically if scene didn't have one yet
            img_asset_id = scene.image_asset_id
            if not img_asset_id:
                updated_scene = generation_service.generate_scene_image(
                    settings,
                    project_id=project_id,
                    scene_id=scene.id,
                    provider=settings.default_image_provider,
                    aspect_ratio="16:9" if target_res == "1920x1080" else "9:16",
                )
                img_asset_id = updated_scene.image_asset_id

            img_path, _ = generation_service.resolve_asset_file(settings, str(img_asset_id))
            dur = max(1.5, float(scene.duration_seconds))
            clip_out = job_work_dir / f"scene_{idx + 1:02d}.mp4"
            ffmpeg_service.render_image_to_mp4_clip(
                settings,
                image_path=img_path,
                output_path=clip_out,
                duration_seconds=dur,
                resolution=target_res,
                fps=fps,
                zoom_in=(idx % 2 == 0),
            )
            clip_paths.append(clip_out)
            clip_durations.append(dur)

            if scene.audio_asset_id:
                try:
                    vo_path, _ = generation_service.resolve_asset_file(settings, scene.audio_asset_id)
                    voiceover_tracks.append((vo_path, cursor_s))
                except FileNotFoundError:
                    pass

            trans_overlap = (
                timeline.transition_duration
                if (trans_type != "cut" and idx < total_scenes - 1 and total_scenes > 1)
                else 0.0
            )
            cursor_s += max(0.5, dur - trans_overlap)

        _update_job(
            settings.db_path,
            job_id,
            progress=68,
            message=f"Applying '{trans_type}' scene transitions...",
        )
        stitched_path = job_work_dir / "stitched.mp4"
        safe_trans_dur = min(
            timeline.transition_duration,
            max(0.2, min(clip_durations) * 0.35),
        )
        ffmpeg_service.concat_clips_with_transition(
            settings,
            clip_paths=clip_paths,
            clip_durations=clip_durations,
            output_path=stitched_path,
            transition_type=trans_type,
            transition_duration=safe_trans_dur,
        )

        # Calculate exact final timeline duration
        actual_dur = ffmpeg_service.probe_duration_seconds(settings, stitched_path) or max(2.0, cursor_s)

        # Optional background music
        music_path: Optional[Path] = None
        if timeline.music_asset_id:
            try:
                music_path, _ = generation_service.resolve_asset_file(settings, timeline.music_asset_id)
            except FileNotFoundError:
                music_path = None

        # Optional SFX cues
        sfx_tracks: list[tuple[Path, float, float]] = []
        for cue in timeline.sfx_cues:
            try:
                sfx_p, _ = generation_service.resolve_asset_file(settings, cue.asset_id)
                sfx_tracks.append((sfx_p, cue.start_seconds, cue.volume))
            except FileNotFoundError:
                continue

        # Optional SRT captions burn-in
        srt_path: Optional[Path] = None
        if use_captions:
            caps = whisper_service.get_project_captions(settings.db_path, project_id)
            if caps:
                srt_path = job_work_dir / "captions.srt"
                srt_path.write_text(whisper_service.captions_to_srt(caps), encoding="utf-8")

        _update_job(
            settings.db_path,
            job_id,
            progress=85,
            message="Encoding final MP4 (H.264 video + AAC audio)...",
        )
        safe_slug = "".join(c if c.isalnum() else "_" for c in workspace.project.title.lower()).strip("_")[:36] or "video"
        final_filename = f"{safe_slug}_{target_res}.mp4"
        temp_final = job_work_dir / final_filename

        ffmpeg_service.finalize_mp4_export(
            settings,
            video_path=stitched_path,
            output_path=temp_final,
            total_duration=actual_dur,
            voiceover_tracks=voiceover_tracks,
            music_path=music_path,
            music_volume=timeline.music_volume,
            sfx_tracks=sfx_tracks,
            srt_path=srt_path,
            animated_title=(timeline.animated_title if include_title else ""),
            resolution=target_res,
        )

        # Save into storage/exports/ uniquely (never overwrites previous exports or originals)
        file_store = FileStore(settings)
        stored = file_store.save_export_bytes(final_filename, temp_final.read_bytes())
        final_dur = ffmpeg_service.probe_duration_seconds(settings, stored.path) or actual_dur

        asset = generation_service._record_asset(
            settings.db_path,
            asset_id=stored.asset_id,
            project_id=project_id,
            asset_type="final_export_mp4",
            storage_zone="exports",
            file_path=stored.path,
            original_filename=stored.original_filename,
            mime_type="video/mp4",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            provider="ffmpeg",
            is_immutable=False,
            metadata={
                "resolution": target_res,
                "video_codec": "h264",
                "audio_codec": "aac",
                "duration_seconds": round(final_dur, 2),
                "transition": trans_type,
                "fps": fps,
            },
        )

        with get_connection(settings.db_path) as conn:
            conn.execute(
                "UPDATE projects SET status = 'exported', updated_at = datetime('now') WHERE id = ?",
                (project_id,),
            )
            conn.commit()

        _update_job(
            settings.db_path,
            job_id,
            status="completed",
            progress=100,
            message="Export complete! Ready to play & download.",
            result={"asset_id": asset.id, "resolution": target_res, "duration_seconds": round(final_dur, 2)},
        )
    except Exception as exc:
        _update_job(
            settings.db_path,
            job_id,
            status="failed",
            progress=100,
            message="Export failed.",
            error_detail=str(exc),
        )
    return get_export_job(settings.db_path, job_id)


def list_export_history(db_path: Path) -> list[ExportHistoryItem]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.*, p.title AS project_title
            FROM assets a
            LEFT JOIN projects p ON p.id = a.project_id
            WHERE a.asset_type = 'final_export_mp4' AND a.storage_zone = 'exports'
            ORDER BY a.created_at DESC
            """
        ).fetchall()
    items: list[ExportHistoryItem] = []
    for row in rows:
        if not Path(row["file_path"]).is_file():
            continue
        try:
            meta = json.loads(row["metadata_json"] or "{}")
        except Exception:
            meta = {}
        aid = str(row["id"])
        items.append(
            ExportHistoryItem(
                asset_id=aid,
                project_id=row["project_id"],
                project_title=row["project_title"],
                original_filename=str(row["original_filename"]),
                file_url=f"/api/export/stream/{aid}",
                download_url=f"/api/export/download/{aid}",
                size_bytes=int(row["size_bytes"]),
                resolution=str(meta.get("resolution", "1080x1920")),
                video_codec=str(meta.get("video_codec", "h264")),
                audio_codec=str(meta.get("audio_codec", "aac")),
                duration_seconds=meta.get("duration_seconds"),
                created_at=str(row["created_at"]),
            )
        )
    return items
