"""Core Phase 4 AI Generation service: Text-to-Image, Script-to-Video, Scenes & Motion Clips."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Optional
import uuid

from app.core.config import Settings
from app.core.database import get_connection
from app.core.file_store import FileStore
from app.models.generation import (
    GeneratedAssetOut,
    ProjectWorkspaceResponse,
    SceneCreateRequest,
    SceneOut,
    SceneUpdateRequest,
)
from app.models.preview import AspectRatio
from app.providers.base import ImageGenerationRequest
from app.providers.image_factory import get_image_provider
from app.providers.llm_provider import get_llm_provider
from app.providers.video_provider import get_video_provider
from app.services import project_service, style_service

GENERATION_DIMENSIONS: dict[AspectRatio, tuple[int, int]] = {
    "1:1": (640, 640),
    "9:16": (540, 960),
    "16:9": (960, 540),
}


class SceneNotFoundError(Exception):
    """Raised when a scene does not exist inside a project."""


def asset_url(asset_id: str) -> str:
    return f"/api/generate/assets/{asset_id}"


def _record_asset(
    db_path: Path,
    *,
    asset_id: str,
    project_id: Optional[str],
    asset_type: str,
    storage_zone: str,
    file_path: Path,
    original_filename: str,
    mime_type: str,
    size_bytes: int,
    sha256: str,
    provider: str,
    is_immutable: bool,
    metadata: dict,
) -> GeneratedAssetOut:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO assets (
                id, project_id, asset_type, storage_zone, file_path,
                original_filename, mime_type, size_bytes, sha256,
                provider, is_immutable, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                asset_id,
                project_id,
                asset_type,
                storage_zone,
                str(file_path),
                original_filename,
                mime_type,
                size_bytes,
                sha256,
                provider,
                1 if is_immutable else 0,
                json.dumps(metadata),
            ),
        )
        row = conn.execute("SELECT created_at FROM assets WHERE id = ?", (asset_id,)).fetchone()
        conn.commit()
    return GeneratedAssetOut(
        id=asset_id,
        asset_type=asset_type,
        storage_zone=storage_zone,
        file_url=asset_url(asset_id),
        mime_type=mime_type,
        provider=provider,
        is_immutable=is_immutable,
        prompt=str(metadata.get("prompt", "")),
        style_name=metadata.get("style_name"),
        created_at=str(row["created_at"]) if row else "",
    )


def _row_to_scene(row) -> SceneOut:
    img_id = row["image_asset_id"]
    vid_id = row["video_asset_id"]
    return SceneOut(
        id=str(row["id"]),
        project_id=str(row["project_id"]),
        scene_order=int(row["scene_order"]),
        title=str(row["title"]),
        narration_text=str(row["narration_text"]),
        visual_prompt=str(row["visual_prompt"]),
        duration_seconds=float(row["duration_seconds"]),
        image_asset_id=img_id,
        image_url=asset_url(img_id) if img_id else None,
        video_asset_id=vid_id,
        video_url=asset_url(vid_id) if vid_id else None,
        audio_asset_id=row["audio_asset_id"],
        status=str(row["status"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def generate_text_to_image(
    settings: Settings,
    *,
    prompt: str,
    style_id: Optional[str] = None,
    provider: str = "mock",
    aspect_ratio: AspectRatio = "9:16",
    project_id: Optional[str] = None,
) -> GeneratedAssetOut:
    """Generate a single AI image and save it immutably into storage/originals/."""
    clean_prompt = prompt.strip()
    style_name = "Freeform"
    category = "general"
    negative_prompt = ""
    palette = ("#00d4ff", "#ff5c1a", "#0e0e14")
    texture_hint = "grain"
    rendered = clean_prompt

    if style_id:
        style = style_service.get_style(settings.db_path, style_id)
        style_name = style.name
        category = style.category
        negative_prompt = style.negative_prompt
        palette = (
            style.palette[0] if len(style.palette) > 0 else "#00d4ff",
            style.palette[1] if len(style.palette) > 1 else "#ff5c1a",
            style.palette[2] if len(style.palette) > 2 else "#0e0e14",
        )
        texture_hint = style.texture_hint
        rendered = style_service.render_style_prompt(style.prompt_template, clean_prompt)

    width, height = GENERATION_DIMENSIONS[aspect_ratio]
    seed = random.SystemRandom().randint(1000, 9999999)
    adapter = get_image_provider(provider, settings)
    generated = adapter.generate_image(
        ImageGenerationRequest(
            prompt=rendered,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            seed=seed,
            style_name=style_name,
            subject=clean_prompt,
            category=category,
            palette=palette,
            texture_hint=texture_hint,
        )
    )

    file_store = FileStore(settings)
    stored = file_store.save_original_bytes(
        f"gen_{style_id or 'image'}{generated.extension}",
        generated.data,
    )
    return _record_asset(
        settings.db_path,
        asset_id=stored.asset_id,
        project_id=project_id,
        asset_type="generated_image",
        storage_zone="originals",
        file_path=stored.path,
        original_filename=stored.original_filename,
        mime_type=generated.mime_type,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        provider=generated.provider,
        is_immutable=True,
        metadata={
            "prompt": clean_prompt,
            "rendered_prompt": rendered,
            "style_id": style_id,
            "style_name": style_name,
            "seed": generated.seed,
            "aspect_ratio": aspect_ratio,
        },
    )


def list_recent_generated_images(db_path: Path, limit: int = 12) -> list[GeneratedAssetOut]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE asset_type = 'generated_image' AND storage_zone = 'originals'
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    results: list[GeneratedAssetOut] = []
    for row in rows:
        if not Path(row["file_path"]).is_file():
            continue
        try:
            meta = json.loads(row["metadata_json"] or "{}")
        except Exception:
            meta = {}
        results.append(
            GeneratedAssetOut(
                id=str(row["id"]),
                asset_type=str(row["asset_type"]),
                storage_zone=str(row["storage_zone"]),
                file_url=asset_url(str(row["id"])),
                mime_type=str(row["mime_type"]),
                provider=str(row["provider"]),
                is_immutable=bool(row["is_immutable"]),
                prompt=str(meta.get("prompt", "")),
                style_name=meta.get("style_name"),
                created_at=str(row["created_at"]),
            )
        )
    return results


def get_workspace(db_path: Path, project_id: str) -> ProjectWorkspaceResponse:
    project = project_service.get_project(db_path, project_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_order ASC",
            (project_id,),
        ).fetchall()
    scenes = [_row_to_scene(r) for r in rows]
    total_dur = round(sum(s.duration_seconds for s in scenes), 1)
    return ProjectWorkspaceResponse(
        project=project,
        scenes=scenes,
        total_duration_seconds=total_dur,
    )


def _get_scene_row(db_path: Path, project_id: str, scene_id: str):
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM scenes WHERE id = ? AND project_id = ?",
            (scene_id, project_id),
        ).fetchone()
    if not row:
        raise SceneNotFoundError(f"Scene '{scene_id}' not found in project '{project_id}'.")
    return row


def plan_script_to_scenes(
    settings: Settings,
    *,
    project_id: str,
    idea: str,
    num_scenes: int = 4,
    llm_provider: str = "mock",
    replace_existing: bool = True,
) -> ProjectWorkspaceResponse:
    project = project_service.get_project(settings.db_path, project_id)
    adapter = get_llm_provider(llm_provider, settings)
    drafts = adapter.plan_scenes(
        idea=idea,
        num_scenes=num_scenes,
        aspect_ratio=project.aspect_ratio,
    )

    with get_connection(settings.db_path) as conn:
        if replace_existing:
            conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))
            start_order = 1
        else:
            row = conn.execute(
                "SELECT COALESCE(MAX(scene_order), 0) AS mx FROM scenes WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            start_order = int(row["mx"]) + 1

        script_text = "\n\n".join(
            f"Scene {start_order + i} — {d.title}: {d.narration_text}"
            for i, d in enumerate(drafts)
        )
        conn.execute(
            "UPDATE projects SET prompt = ?, script = ?, updated_at = datetime('now') WHERE id = ?",
            (idea.strip(), script_text, project_id),
        )
        for i, draft in enumerate(drafts):
            conn.execute(
                """
                INSERT INTO scenes (
                    id, project_id, scene_order, title, narration_text,
                    visual_prompt, duration_seconds, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'planned')
                """,
                (
                    f"scn-{uuid.uuid4().hex[:8]}",
                    project_id,
                    start_order + i,
                    draft.title,
                    draft.narration_text,
                    draft.visual_prompt,
                    draft.duration_seconds,
                ),
            )
        conn.commit()
    return get_workspace(settings.db_path, project_id)


def create_scene(
    db_path: Path, project_id: str, payload: SceneCreateRequest
) -> SceneOut:
    project_service.get_project(db_path, project_id)
    scene_id = f"scn-{uuid.uuid4().hex[:8]}"
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COALESCE(MAX(scene_order), 0) AS mx FROM scenes WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        next_order = int(row["mx"]) + 1
        conn.execute(
            """
            INSERT INTO scenes (
                id, project_id, scene_order, title, narration_text,
                visual_prompt, duration_seconds, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'planned')
            """,
            (
                scene_id,
                project_id,
                next_order,
                payload.title.strip(),
                payload.narration_text.strip(),
                payload.visual_prompt.strip(),
                payload.duration_seconds,
            ),
        )
        conn.commit()
    return _row_to_scene(_get_scene_row(db_path, project_id, scene_id))


def update_scene(
    db_path: Path, project_id: str, scene_id: str, payload: SceneUpdateRequest
) -> SceneOut:
    _get_scene_row(db_path, project_id, scene_id)
    data = payload.model_dump(exclude_unset=True)
    if data:
        updates = [f"{col} = ?" for col in data]
        params = [data[col] for col in data]
        updates.append("updated_at = datetime('now')")
        params.extend([scene_id, project_id])
        with get_connection(db_path) as conn:
            conn.execute(
                f"UPDATE scenes SET {', '.join(updates)} WHERE id = ? AND project_id = ?",
                params,
            )
            conn.commit()
    return _row_to_scene(_get_scene_row(db_path, project_id, scene_id))


def delete_scene(db_path: Path, project_id: str, scene_id: str) -> None:
    _get_scene_row(db_path, project_id, scene_id)
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM scenes WHERE id = ? AND project_id = ?", (scene_id, project_id)
        )
        conn.commit()


def generate_scene_image(
    settings: Settings,
    *,
    project_id: str,
    scene_id: str,
    provider: str = "mock",
    aspect_ratio: Optional[AspectRatio] = None,
) -> SceneOut:
    project = project_service.get_project(settings.db_path, project_id)
    scene_row = _get_scene_row(settings.db_path, project_id, scene_id)
    ratio = aspect_ratio or (
        project.aspect_ratio if project.aspect_ratio in GENERATION_DIMENSIONS else "9:16"
    )
    asset = generate_text_to_image(
        settings,
        prompt=str(scene_row["visual_prompt"]),
        style_id=project.selected_style_id,
        provider=provider,
        aspect_ratio=ratio,  # type: ignore[arg-type]
        project_id=project_id,
    )
    with get_connection(settings.db_path) as conn:
        conn.execute(
            """
            UPDATE scenes
            SET image_asset_id = ?, status = 'image_ready', updated_at = datetime('now')
            WHERE id = ? AND project_id = ?
            """,
            (asset.id, scene_id, project_id),
        )
        conn.commit()
    return _row_to_scene(_get_scene_row(settings.db_path, project_id, scene_id))


def generate_scene_video(
    settings: Settings,
    *,
    project_id: str,
    scene_id: str,
    video_provider: str = "motion_fallback",
    image_provider: str = "mock",
) -> SceneOut:
    """Strictly requires an approved style before generating video clips."""
    project_service.assert_style_approved(settings.db_path, project_id)
    scene_row = _get_scene_row(settings.db_path, project_id, scene_id)

    # Ensure the scene has an immutable base image first
    img_asset_id = scene_row["image_asset_id"]
    if not img_asset_id:
        updated = generate_scene_image(
            settings,
            project_id=project_id,
            scene_id=scene_id,
            provider=image_provider,
        )
        img_asset_id = updated.image_asset_id

    img_path, _mime = resolve_asset_file(settings, str(img_asset_id))
    image_bytes = img_path.read_bytes()

    vid_adapter = get_video_provider(video_provider, settings)
    clip = vid_adapter.generate_from_image(
        image_bytes=image_bytes,
        prompt=str(scene_row["visual_prompt"]),
        duration_seconds=float(scene_row["duration_seconds"]),
    )

    file_store = FileStore(settings)
    stored_clip = file_store.save_working_bytes(
        f"{scene_id}_clip{clip.extension}",
        clip.data,
    )
    clip_asset = _record_asset(
        settings.db_path,
        asset_id=stored_clip.asset_id,
        project_id=project_id,
        asset_type="scene_video_clip",
        storage_zone="working",
        file_path=stored_clip.path,
        original_filename=stored_clip.original_filename,
        mime_type=clip.mime_type,
        size_bytes=stored_clip.size_bytes,
        sha256=stored_clip.sha256,
        provider=clip.provider,
        is_immutable=False,
        metadata={"scene_id": scene_id, "source_image_asset_id": img_asset_id},
    )

    with get_connection(settings.db_path) as conn:
        conn.execute(
            """
            UPDATE scenes
            SET video_asset_id = ?, status = 'video_ready', updated_at = datetime('now')
            WHERE id = ? AND project_id = ?
            """,
            (clip_asset.id, scene_id, project_id),
        )
        conn.commit()
    return _row_to_scene(_get_scene_row(settings.db_path, project_id, scene_id))


def generate_all_scenes(
    settings: Settings,
    *,
    project_id: str,
    image_provider: str = "mock",
    video_provider: str = "motion_fallback",
    regenerate_existing: bool = False,
) -> ProjectWorkspaceResponse:
    """Scene-by-scene generator — strictly locked until a style preview is approved."""
    project_service.assert_style_approved(settings.db_path, project_id)
    workspace = get_workspace(settings.db_path, project_id)
    for scene in workspace.scenes:
        if regenerate_existing or not scene.image_asset_id:
            generate_scene_image(
                settings,
                project_id=project_id,
                scene_id=scene.id,
                provider=image_provider,
            )
        if regenerate_existing or not scene.video_asset_id:
            generate_scene_video(
                settings,
                project_id=project_id,
                scene_id=scene.id,
                video_provider=video_provider,
                image_provider=image_provider,
            )
    with get_connection(settings.db_path) as conn:
        conn.execute(
            "UPDATE projects SET status = 'scenes_generated', updated_at = datetime('now') WHERE id = ?",
            (project_id,),
        )
        conn.commit()
    return get_workspace(settings.db_path, project_id)


def resolve_asset_file(settings: Settings, asset_id: str) -> tuple[Path, str]:
    with get_connection(settings.db_path) as conn:
        row = conn.execute(
            "SELECT file_path, mime_type FROM assets WHERE id = ?",
            (asset_id,),
        ).fetchone()
    if not row:
        raise FileNotFoundError("Asset not found.")
    file_path = Path(row["file_path"]).resolve()
    storage_root = settings.storage_dir.resolve()
    if storage_root not in file_path.parents or not file_path.is_file():
        raise FileNotFoundError("Asset file missing on disk.")
    return file_path, str(row["mime_type"] or "application/octet-stream")
