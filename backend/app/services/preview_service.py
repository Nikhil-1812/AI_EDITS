"""Style preview generation, deterministic caching, regeneration, and animated preview loops."""

from __future__ import annotations

import hashlib
import json
import random
import uuid
from pathlib import Path
from typing import Literal, Optional

from app.core.config import Settings
from app.core.database import get_connection
from app.core.file_store import FileStore
from app.models.preview import AspectRatio, PreviewCompareResponse, PreviewResult
from app.providers.base import ImageGenerationRequest
from app.providers.image_factory import get_image_provider
from app.services import style_service
from app.services.animation_service import create_animated_preview_gif

ASPECT_DIMENSIONS: dict[AspectRatio, tuple[int, int]] = {
    "1:1": (512, 512),
    "9:16": (384, 682),
    "16:9": (640, 360),
}


def compute_preview_cache_key(
    *,
    style_id: str,
    subject: str,
    provider: str,
    aspect_ratio: str,
    preview_type: Literal["image", "animation"],
    prompt_template: str,
) -> str:
    raw = "|".join(
        [
            style_id.strip().lower(),
            " ".join(subject.strip().lower().split()),
            provider.strip().lower(),
            aspect_ratio.strip(),
            preview_type,
            prompt_template.strip(),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _file_url(asset_id: str) -> str:
    return f"/api/previews/file/{asset_id}"


def _lookup_cached_preview(db_path: Path, cache_key: str) -> tuple[dict, dict] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT sp.*, a.file_path, a.mime_type, a.metadata_json
            FROM style_previews sp
            JOIN assets a ON a.id = sp.asset_id
            WHERE sp.cache_key = ?
            """,
            (cache_key,),
        ).fetchone()
    if not row:
        return None
    file_path = Path(row["file_path"])
    if not file_path.is_file():
        return None
    try:
        meta = json.loads(row["metadata_json"] or "{}")
    except Exception:
        meta = {}
    return dict(row), meta


def _upsert_preview_record(
    db_path: Path,
    *,
    cache_key: str,
    style_id: str,
    subject: str,
    provider: str,
    aspect_ratio: str,
    preview_type: Literal["image", "animation"],
    asset_id: str,
    file_path: Path,
    original_filename: str,
    mime_type: str,
    size_bytes: int,
    sha256: str,
    metadata: dict,
) -> tuple[str, str]:
    preview_id = uuid.uuid4().hex
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO assets (
                id, project_id, asset_type, storage_zone, file_path,
                original_filename, mime_type, size_bytes, sha256,
                provider, is_immutable, metadata_json
            ) VALUES (?, NULL, ?, 'cache', ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                asset_id,
                f"style_preview_{preview_type}",
                str(file_path),
                original_filename,
                mime_type,
                size_bytes,
                sha256,
                provider,
                json.dumps(metadata),
            ),
        )
        conn.execute(
            """
            INSERT INTO style_previews (
                id, cache_key, style_id, subject, provider,
                aspect_ratio, preview_type, asset_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                id = excluded.id,
                asset_id = excluded.asset_id,
                created_at = datetime('now')
            """,
            (
                preview_id,
                cache_key,
                style_id,
                subject.strip(),
                provider,
                aspect_ratio,
                preview_type,
                asset_id,
            ),
        )
        row = conn.execute(
            "SELECT id, created_at FROM style_previews WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        conn.commit()
    return str(row["id"]), str(row["created_at"])


def generate_style_preview(
    settings: Settings,
    *,
    style_id: str,
    subject: str,
    provider: str = "mock",
    aspect_ratio: AspectRatio = "1:1",
    force_regenerate: bool = False,
    animate: bool = False,
) -> PreviewResult:
    """Generate (or reuse from cache) a sample image and optional animated loop for a style."""
    style = style_service.get_style(settings.db_path, style_id)
    clean_subject = " ".join(subject.strip().split())
    rendered_prompt = style_service.render_style_prompt(style.prompt_template, clean_subject)
    file_store = FileStore(settings)

    image_cache_key = compute_preview_cache_key(
        style_id=style.id,
        subject=clean_subject,
        provider=provider,
        aspect_ratio=aspect_ratio,
        preview_type="image",
        prompt_template=style.prompt_template,
    )

    cached_img = None if force_regenerate else _lookup_cached_preview(settings.db_path, image_cache_key)
    image_cache_hit = False

    if cached_img:
        img_row, img_meta = cached_img
        img_asset_id = str(img_row["asset_id"])
        img_preview_id = str(img_row["id"])
        img_created_at = str(img_row["created_at"])
        img_seed = int(img_meta.get("seed", 0))
        img_bytes = Path(img_row["file_path"]).read_bytes()
        image_cache_hit = True
    else:
        adapter = get_image_provider(provider, settings)
        width, height = ASPECT_DIMENSIONS[aspect_ratio]
        if force_regenerate:
            seed = random.SystemRandom().randint(1000, 9999999)
        else:
            # Stable seed for the same style+subject ensures crisp deterministic first render
            seed = int(image_cache_key[:8], 16) % 9999999

        palette_tuple = (
            style.palette[0] if len(style.palette) > 0 else "#00d4ff",
            style.palette[1] if len(style.palette) > 1 else "#ff5c1a",
            style.palette[2] if len(style.palette) > 2 else "#0e0e14",
        )
        generated = adapter.generate_image(
            ImageGenerationRequest(
                prompt=rendered_prompt,
                negative_prompt=style.negative_prompt,
                width=width,
                height=height,
                seed=seed,
                style_name=style.name,
                subject=clean_subject,
                category=style.category,
                palette=palette_tuple,
                texture_hint=style.texture_hint,
            )
        )
        storage_key = f"{image_cache_key}_{seed}" if force_regenerate else image_cache_key
        stored = file_store.save_cache_bytes(
            storage_key,
            f"{style.id}{generated.extension}",
            generated.data,
        )
        img_asset_id = stored.asset_id
        img_seed = generated.seed
        img_bytes = generated.data
        img_preview_id, img_created_at = _upsert_preview_record(
            settings.db_path,
            cache_key=image_cache_key,
            style_id=style.id,
            subject=clean_subject,
            provider=generated.provider,
            aspect_ratio=aspect_ratio,
            preview_type="image",
            asset_id=img_asset_id,
            file_path=stored.path,
            original_filename=stored.original_filename,
            mime_type=generated.mime_type,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            metadata={"seed": img_seed, "width": generated.width, "height": generated.height},
        )

    image_url = _file_url(img_asset_id)
    animation_url: Optional[str] = None
    final_preview_type: Literal["image", "animation"] = "image"
    final_asset_id = img_asset_id
    final_preview_id = img_preview_id
    final_cache_key = image_cache_key
    final_cache_hit = image_cache_hit
    final_created_at = img_created_at

    if animate:
        anim_cache_key = compute_preview_cache_key(
            style_id=style.id,
            subject=clean_subject,
            provider=provider,
            aspect_ratio=aspect_ratio,
            preview_type="animation",
            prompt_template=style.prompt_template,
        )
        cached_anim = (
            None if force_regenerate else _lookup_cached_preview(settings.db_path, anim_cache_key)
        )
        if cached_anim:
            anim_row, _anim_meta = cached_anim
            anim_asset_id = str(anim_row["asset_id"])
            animation_url = _file_url(anim_asset_id)
            final_asset_id = anim_asset_id
            final_preview_id = str(anim_row["id"])
            final_cache_key = anim_cache_key
            final_created_at = str(anim_row["created_at"])
            final_cache_hit = image_cache_hit
        else:
            gif_bytes = create_animated_preview_gif(img_bytes)
            storage_key = f"{anim_cache_key}_{img_seed}" if force_regenerate else anim_cache_key
            stored_anim = file_store.save_cache_bytes(
                storage_key,
                f"{style.id}_loop.gif",
                gif_bytes,
            )
            anim_preview_id, anim_created_at = _upsert_preview_record(
                settings.db_path,
                cache_key=anim_cache_key,
                style_id=style.id,
                subject=clean_subject,
                provider=provider,
                aspect_ratio=aspect_ratio,
                preview_type="animation",
                asset_id=stored_anim.asset_id,
                file_path=stored_anim.path,
                original_filename=stored_anim.original_filename,
                mime_type="image/gif",
                size_bytes=stored_anim.size_bytes,
                sha256=stored_anim.sha256,
                metadata={"seed": img_seed, "source_asset_id": img_asset_id},
            )
            animation_url = _file_url(stored_anim.asset_id)
            final_asset_id = stored_anim.asset_id
            final_preview_id = anim_preview_id
            final_cache_key = anim_cache_key
            final_created_at = anim_created_at
            final_cache_hit = False
        final_preview_type = "animation"
    else:
        # Opportunistically attach an existing cached animation URL if one already exists
        anim_cache_key = compute_preview_cache_key(
            style_id=style.id,
            subject=clean_subject,
            provider=provider,
            aspect_ratio=aspect_ratio,
            preview_type="animation",
            prompt_template=style.prompt_template,
        )
        if not force_regenerate:
            existing_anim = _lookup_cached_preview(settings.db_path, anim_cache_key)
            if existing_anim:
                animation_url = _file_url(str(existing_anim[0]["asset_id"]))

    return PreviewResult(
        id=final_preview_id,
        cache_key=final_cache_key,
        style_id=style.id,
        style_name=style.name,
        category=style.category,
        palette=style.palette,
        texture_hint=style.texture_hint,
        subject=clean_subject,
        provider=provider,
        aspect_ratio=aspect_ratio,
        preview_type=final_preview_type,
        asset_id=final_asset_id,
        file_url=_file_url(final_asset_id),
        image_url=image_url,
        animation_url=animation_url,
        seed=img_seed,
        cache_hit=final_cache_hit,
        rendered_prompt=rendered_prompt,
        created_at=final_created_at,
    )


def compare_styles(
    settings: Settings,
    *,
    style_ids: list[str],
    subject: str,
    provider: str = "mock",
    aspect_ratio: AspectRatio = "1:1",
    force_regenerate: bool = False,
    animate: bool = False,
) -> PreviewCompareResponse:
    # Deduplicate while preserving user order
    unique_ids: list[str] = []
    for sid in style_ids:
        if sid not in unique_ids:
            unique_ids.append(sid)

    previews: list[PreviewResult] = []
    hits = 0
    fresh = 0
    for sid in unique_ids:
        item = generate_style_preview(
            settings,
            style_id=sid,
            subject=subject,
            provider=provider,
            aspect_ratio=aspect_ratio,
            force_regenerate=force_regenerate,
            animate=animate,
        )
        previews.append(item)
        if item.cache_hit:
            hits += 1
        else:
            fresh += 1

    return PreviewCompareResponse(
        subject=" ".join(subject.strip().split()),
        provider=provider,
        aspect_ratio=aspect_ratio,
        cache_hits=hits,
        fresh_generations=fresh,
        previews=previews,
    )


def get_latest_previews_by_style(db_path: Path) -> dict[str, dict[str, str]]:
    """Return latest cached image/animation URLs per style_id for gallery badges."""
    result: dict[str, dict[str, str]] = {}
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT sp.style_id, sp.preview_type, sp.asset_id, sp.subject, a.file_path
            FROM style_previews sp
            JOIN assets a ON a.id = sp.asset_id
            ORDER BY sp.created_at DESC
            """
        ).fetchall()
    for row in rows:
        if not Path(row["file_path"]).is_file():
            continue
        sid = str(row["style_id"])
        entry = result.setdefault(sid, {})
        ptype = str(row["preview_type"])
        if ptype == "image" and "image_url" not in entry:
            entry["image_url"] = _file_url(str(row["asset_id"]))
            entry["subject"] = str(row["subject"])
        elif ptype == "animation" and "animation_url" not in entry:
            entry["animation_url"] = _file_url(str(row["asset_id"]))
    return result


def resolve_preview_asset(settings: Settings, asset_id: str) -> tuple[Path, str]:
    """Safely look up a cached preview file path & MIME type."""
    with get_connection(settings.db_path) as conn:
        row = conn.execute(
            """
            SELECT file_path, mime_type, storage_zone
            FROM assets
            WHERE id = ? AND storage_zone = 'cache'
            """,
            (asset_id,),
        ).fetchone()
    if not row:
        raise FileNotFoundError("Preview asset not found.")
    file_path = Path(row["file_path"]).resolve()
    cache_root = settings.style_previews_dir.resolve()
    if cache_root not in file_path.parents or not file_path.is_file():
        raise FileNotFoundError("Preview file is missing on disk.")
    return file_path, str(row["mime_type"] or "application/octet-stream")
