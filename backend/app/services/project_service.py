"""Project lifecycle & strict Style Approval Gate service."""

from __future__ import annotations

import uuid
from pathlib import Path

from app.core.database import get_connection
from app.models.preview import FinalGenerationGateResponse, ProjectCreateRequest, ProjectOut
from app.services import style_service


class ProjectNotFoundError(Exception):
    """Raised when a project ID does not exist."""


class StyleApprovalRequiredError(Exception):
    """Raised when final video generation is attempted before approving a style."""


def _row_to_project(row) -> ProjectOut:
    return ProjectOut(
        id=str(row["id"]),
        title=str(row["title"]),
        prompt=str(row["prompt"]),
        aspect_ratio=str(row["aspect_ratio"]),
        selected_style_id=row["selected_style_id"],
        selected_style_name=row["selected_style_name"],
        style_approved=bool(row["style_approved"]),
        style_approved_at=row["style_approved_at"],
        status=str(row["status"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def list_projects(db_path: Path) -> list[ProjectOut]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT p.*, s.name AS selected_style_name
            FROM projects p
            LEFT JOIN styles s ON s.id = p.selected_style_id
            ORDER BY p.updated_at DESC
            """
        ).fetchall()
    return [_row_to_project(row) for row in rows]


def get_project(db_path: Path, project_id: str) -> ProjectOut:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT p.*, s.name AS selected_style_name
            FROM projects p
            LEFT JOIN styles s ON s.id = p.selected_style_id
            WHERE p.id = ?
            """,
            (project_id,),
        ).fetchone()
    if not row:
        raise ProjectNotFoundError(f"Project '{project_id}' not found.")
    return _row_to_project(row)


def create_project(db_path: Path, payload: ProjectCreateRequest) -> ProjectOut:
    project_id = f"proj-{uuid.uuid4().hex[:10]}"
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO projects (id, title, prompt, aspect_ratio, style_approved, status)
            VALUES (?, ?, ?, ?, 0, 'draft')
            """,
            (project_id, payload.title.strip(), payload.prompt.strip(), payload.aspect_ratio),
        )
        conn.commit()
    return get_project(db_path, project_id)


def select_project_style(db_path: Path, project_id: str, style_id: str) -> ProjectOut:
    """Select a candidate style — resets approval until the user explicitly approves it."""
    current = get_project(db_path, project_id)
    style_service.get_style(db_path, style_id)
    keep_approved = 1 if (current.selected_style_id == style_id and current.style_approved) else 0
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE projects
            SET selected_style_id = ?,
                style_approved = ?,
                style_approved_at = CASE WHEN ? = 1 THEN style_approved_at ELSE NULL END,
                status = CASE WHEN ? = 1 THEN 'style_approved' ELSE 'draft' END,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (style_id, keep_approved, keep_approved, keep_approved, project_id),
        )
        conn.commit()
    return get_project(db_path, project_id)


def approve_project_style(db_path: Path, project_id: str, style_id: str) -> ProjectOut:
    """Explicitly approve a style preview to unlock final video generation."""
    get_project(db_path, project_id)
    style_service.get_style(db_path, style_id)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE projects
            SET selected_style_id = ?,
                style_approved = 1,
                style_approved_at = datetime('now'),
                status = 'style_approved',
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (style_id, project_id),
        )
        conn.commit()
    return get_project(db_path, project_id)


def revoke_project_style(db_path: Path, project_id: str) -> ProjectOut:
    """Re-lock the final video gate so the user can pick a different style."""
    get_project(db_path, project_id)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE projects
            SET style_approved = 0,
                style_approved_at = NULL,
                status = 'draft',
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (project_id,),
        )
        conn.commit()
    return get_project(db_path, project_id)


def assert_style_approved(db_path: Path, project_id: str) -> FinalGenerationGateResponse:
    """Strict safety gate: refuses final video generation until a style is approved."""
    project = get_project(db_path, project_id)
    if not project.style_approved or not project.selected_style_id:
        raise StyleApprovalRequiredError(
            "Final video generation is locked. Preview and approve a style first before generating."
        )
    return FinalGenerationGateResponse(
        allowed=True,
        project_id=project.id,
        approved_style_id=project.selected_style_id,
        approved_style_name=project.selected_style_name or project.selected_style_id,
        message=(
            f"Style '{project.selected_style_name}' is approved! "
            "Final video generation is unlocked (full generator arrives in Phase 4)."
        ),
    )
