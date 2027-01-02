"""Style Library service: seeding, filtering, custom style CRUD, remixing, and prompt rendering."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Literal, Optional

from app.core.config import Settings
from app.core.database import get_connection
from app.models.style import (
    CategoryCount,
    StyleCreate,
    StyleListResponse,
    StyleOut,
    StyleUpdate,
)
from app.services import style_reference_service

DEFAULT_STYLES_FILE = Path(__file__).resolve().parents[1] / "data" / "default_styles.json"
_SLUG_RE = re.compile(r"[^a-z0-9]+")


class StyleNotFoundError(Exception):
    """Raised when a style ID does not exist."""


class StyleConflictError(Exception):
    """Raised when creating/updating a style would duplicate an existing name."""


class BuiltinStyleProtectedError(Exception):
    """Raised when attempting to delete or overwrite a built-in style."""


def _slugify(value: str) -> str:
    slug = _SLUG_RE.sub("-", value.lower()).strip("-")
    return slug[:40] or "style"


def _row_to_style(row: sqlite3.Row, settings: Optional[Settings] = None) -> StyleOut:
    try:
        palette = json.loads(row["palette_json"])
    except Exception:
        palette = ["#00d4ff", "#ff5c1a", "#0f172a"]
    try:
        tags = json.loads(row["tags_json"])
    except Exception:
        tags = []

    style_id = str(row["id"])
    style_name = str(row["name"])
    custom_vid_id = row["reference_video_asset_id"] if "reference_video_asset_id" in row.keys() else None
    has_video = bool(custom_vid_id)
    if not has_video and settings is not None:
        has_video = style_reference_service.generated_clip_path(settings, style_id).is_file()

    return StyleOut(
        id=style_id,
        name=style_name,
        description=row["description"],
        prompt_template=row["prompt_template"],
        negative_prompt=row["negative_prompt"],
        category=row["category"],
        is_custom=bool(row["is_custom"]),
        is_favorite=bool(row["is_favorite"]),
        palette=palette,
        texture_hint=row["texture_hint"] or "clean",
        tags=tags,
        has_reference_video=has_video,
        reference_video_url=f"/api/styles/{style_id}/reference-video" if has_video else None,
        reference_links=style_reference_service.build_social_reference_links(style_name, tags),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def ensure_subject_placeholder(prompt_template: str) -> str:
    """Keep user templates clean and always able to inject a subject."""
    cleaned = prompt_template.strip()
    if "{subject}" not in cleaned:
        return f"{{subject}}, {cleaned}"
    return cleaned


def render_style_prompt(prompt_template: str, subject: str) -> str:
    """Insert a subject into a style prompt template safely."""
    clean_subject = subject.strip()
    template = ensure_subject_placeholder(prompt_template)
    return template.replace("{subject}", clean_subject)


def seed_default_styles(db_path: Path, seed_file: Path = DEFAULT_STYLES_FILE) -> int:
    """Insert built-in styles if missing (idempotent; never overwrites user edits/favorites)."""
    if not seed_file.is_file():
        return 0
    items = json.loads(seed_file.read_text(encoding="utf-8"))
    inserted = 0
    with get_connection(db_path) as conn:
        for item in items:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO styles (
                    id, name, description, prompt_template, negative_prompt,
                    category, is_custom, is_favorite, palette_json, texture_hint, tags_json
                ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?)
                """,
                (
                    item["id"],
                    item["name"],
                    item.get("description", ""),
                    ensure_subject_placeholder(item["prompt_template"]),
                    item.get("negative_prompt", ""),
                    item.get("category", "general").lower(),
                    json.dumps(item.get("palette", ["#00d4ff", "#ff5c1a", "#0f172a"])),
                    item.get("texture_hint", "clean"),
                    json.dumps(item.get("tags", [])),
                ),
            )
            inserted += cursor.rowcount
        conn.commit()
    return inserted


def list_styles(
    db_path: Path,
    *,
    search: str = "",
    category: str = "",
    source: Literal["all", "builtin", "custom"] = "all",
    favorites_only: bool = False,
    settings: Optional[Settings] = None,
) -> StyleListResponse:
    clauses: list[str] = []
    params: list[object] = []

    if search.strip():
        pattern = f"%{search.strip().lower()}%"
        clauses.append(
            "(LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(tags_json) LIKE ? OR LOWER(category) LIKE ?)"
        )
        params.extend([pattern, pattern, pattern, pattern])

    if category.strip() and category.strip().lower() != "all":
        clauses.append("LOWER(category) = ?")
        params.append(category.strip().lower())

    if source == "builtin":
        clauses.append("is_custom = 0")
    elif source == "custom":
        clauses.append("is_custom = 1")

    if favorites_only:
        clauses.append("is_favorite = 1")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT * FROM styles
        {where_sql}
        ORDER BY is_favorite DESC, is_custom DESC, LOWER(name) ASC
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN is_custom = 0 THEN 1 ELSE 0 END) AS builtin_count,
                SUM(CASE WHEN is_custom = 1 THEN 1 ELSE 0 END) AS custom_count,
                SUM(CASE WHEN is_favorite = 1 THEN 1 ELSE 0 END) AS favorite_count
            FROM styles
            """
        ).fetchone()

    styles = [_row_to_style(row, settings) for row in rows]
    return StyleListResponse(
        total=int(counts["total"] or 0),
        builtin_count=int(counts["builtin_count"] or 0),
        custom_count=int(counts["custom_count"] or 0),
        favorite_count=int(counts["favorite_count"] or 0),
        styles=styles,
    )


def list_categories(db_path: Path) -> list[CategoryCount]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT LOWER(category) AS name, COUNT(*) AS count
            FROM styles
            GROUP BY LOWER(category)
            ORDER BY count DESC, name ASC
            """
        ).fetchall()
    return [CategoryCount(name=row["name"], count=int(row["count"])) for row in rows]


def get_style(db_path: Path, style_id: str, settings: Optional[Settings] = None) -> StyleOut:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM styles WHERE id = ?", (style_id,)).fetchone()
    if not row:
        raise StyleNotFoundError(f"Style '{style_id}' not found.")
    return _row_to_style(row, settings)


def attach_reference_video_asset(db_path: Path, style_id: str, asset_id: str) -> None:
    """Attach a user-uploaded custom MP4/WebM reference clip to any style."""
    get_style(db_path, style_id)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE styles SET reference_video_asset_id = ?, updated_at = datetime('now') WHERE id = ?",
            (asset_id, style_id),
        )
        conn.commit()


def get_reference_video_asset_id(db_path: Path, style_id: str) -> Optional[str]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT reference_video_asset_id FROM styles WHERE id = ?",
            (style_id,),
        ).fetchone()
    return str(row["reference_video_asset_id"]) if row and row["reference_video_asset_id"] else None


def create_custom_style(db_path: Path, payload: StyleCreate) -> StyleOut:
    style_id = f"custom-{_slugify(payload.name)}-{uuid.uuid4().hex[:6]}"
    prompt_template = ensure_subject_placeholder(payload.prompt_template)

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM styles WHERE LOWER(name) = LOWER(?)", (payload.name,)
        ).fetchone()
        if existing:
            raise StyleConflictError(f"A style named '{payload.name}' already exists.")

        conn.execute(
            """
            INSERT INTO styles (
                id, name, description, prompt_template, negative_prompt,
                category, is_custom, is_favorite, palette_json, texture_hint, tags_json
            ) VALUES (?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?)
            """,
            (
                style_id,
                payload.name,
                payload.description.strip(),
                prompt_template,
                payload.negative_prompt.strip(),
                payload.category,
                json.dumps(payload.palette),
                payload.texture_hint,
                json.dumps(payload.tags),
            ),
        )
        conn.commit()
    return get_style(db_path, style_id)


def update_style(db_path: Path, style_id: str, payload: StyleUpdate) -> StyleOut:
    current = get_style(db_path, style_id)
    data = payload.model_dump(exclude_unset=True)

    # Built-in styles allow toggling favorite, while core fields stay protected (remix to customize!)
    core_fields = set(data.keys()) - {"is_favorite"}
    if not current.is_custom and core_fields:
        raise BuiltinStyleProtectedError(
            "Built-in styles cannot be edited directly. Use 'Remix as Custom' to make an editable copy."
        )

    updates: list[str] = []
    params: list[object] = []

    with get_connection(db_path) as conn:
        if "name" in data and data["name"] is not None:
            existing = conn.execute(
                "SELECT id FROM styles WHERE LOWER(name) = LOWER(?) AND id != ?",
                (data["name"], style_id),
            ).fetchone()
            if existing:
                raise StyleConflictError(f"A style named '{data['name']}' already exists.")
            updates.append("name = ?")
            params.append(data["name"])

        if "description" in data and data["description"] is not None:
            updates.append("description = ?")
            params.append(data["description"].strip())

        if "prompt_template" in data and data["prompt_template"] is not None:
            updates.append("prompt_template = ?")
            params.append(ensure_subject_placeholder(data["prompt_template"]))

        if "negative_prompt" in data and data["negative_prompt"] is not None:
            updates.append("negative_prompt = ?")
            params.append(data["negative_prompt"].strip())

        if "category" in data and data["category"] is not None:
            updates.append("category = ?")
            params.append(data["category"])

        if "palette" in data and data["palette"] is not None:
            updates.append("palette_json = ?")
            params.append(json.dumps(data["palette"]))

        if "texture_hint" in data and data["texture_hint"] is not None:
            updates.append("texture_hint = ?")
            params.append(data["texture_hint"])

        if "tags" in data and data["tags"] is not None:
            updates.append("tags_json = ?")
            params.append(json.dumps(data["tags"]))

        if "is_favorite" in data and data["is_favorite"] is not None:
            updates.append("is_favorite = ?")
            params.append(1 if data["is_favorite"] else 0)

        if updates:
            updates.append("updated_at = datetime('now')")
            params.append(style_id)
            conn.execute(
                f"UPDATE styles SET {', '.join(updates)} WHERE id = ?",
                params,
            )
            conn.commit()

    return get_style(db_path, style_id)


def toggle_favorite(db_path: Path, style_id: str) -> StyleOut:
    current = get_style(db_path, style_id)
    return update_style(db_path, style_id, StyleUpdate(is_favorite=not current.is_favorite))


def duplicate_style(db_path: Path, style_id: str, new_name: Optional[str] = None) -> StyleOut:
    source = get_style(db_path, style_id)
    candidate_name = (new_name or f"{source.name} Remix").strip()

    # Ensure unique name automatically when user doesn't provide one
    with get_connection(db_path) as conn:
        suffix = 2
        base_name = candidate_name
        while conn.execute(
            "SELECT 1 FROM styles WHERE LOWER(name) = LOWER(?)", (candidate_name,)
        ).fetchone():
            if new_name:
                raise StyleConflictError(f"A style named '{candidate_name}' already exists.")
            candidate_name = f"{base_name} {suffix}"
            suffix += 1

    return create_custom_style(
        db_path,
        StyleCreate(
            name=candidate_name,
            description=source.description,
            prompt_template=source.prompt_template,
            negative_prompt=source.negative_prompt,
            category=source.category,
            palette=source.palette,
            texture_hint=source.texture_hint,  # type: ignore[arg-type]
            tags=source.tags,
        ),
    )


def delete_custom_style(db_path: Path, style_id: str) -> None:
    current = get_style(db_path, style_id)
    if not current.is_custom:
        raise BuiltinStyleProtectedError(
            "Built-in styles cannot be deleted so your core library stays intact."
        )
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM styles WHERE id = ?", (style_id,))
        conn.commit()
