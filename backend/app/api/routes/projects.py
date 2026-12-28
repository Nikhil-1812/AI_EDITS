"""API routes for Projects and the strict Style Approval Gate."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.models.preview import (
    FinalGenerationGateResponse,
    ProjectCreateRequest,
    ProjectOut,
    ProjectStyleActionRequest,
)
from app.services import project_service
from app.services.project_service import ProjectNotFoundError, StyleApprovalRequiredError
from app.services.style_service import StyleNotFoundError

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(settings: Settings = Depends(get_settings)) -> list[ProjectOut]:
    return project_service.list_projects(settings.db_path)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    settings: Settings = Depends(get_settings),
) -> ProjectOut:
    return project_service.create_project(settings.db_path, payload)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str, settings: Settings = Depends(get_settings)) -> ProjectOut:
    try:
        return project_service.get_project(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{project_id}/select-style", response_model=ProjectOut)
def select_style(
    project_id: str,
    payload: ProjectStyleActionRequest,
    settings: Settings = Depends(get_settings),
) -> ProjectOut:
    try:
        return project_service.select_project_style(settings.db_path, project_id, payload.style_id)
    except (ProjectNotFoundError, StyleNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{project_id}/approve-style", response_model=ProjectOut)
def approve_style(
    project_id: str,
    payload: ProjectStyleActionRequest,
    settings: Settings = Depends(get_settings),
) -> ProjectOut:
    try:
        return project_service.approve_project_style(settings.db_path, project_id, payload.style_id)
    except (ProjectNotFoundError, StyleNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{project_id}/revoke-style", response_model=ProjectOut)
def revoke_style(project_id: str, settings: Settings = Depends(get_settings)) -> ProjectOut:
    try:
        return project_service.revoke_project_style(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{project_id}/generate-final", response_model=FinalGenerationGateResponse)
def check_final_generation_gate(
    project_id: str,
    settings: Settings = Depends(get_settings),
) -> FinalGenerationGateResponse:
    """Enforces the rule: never generate final video until the user approves a style."""
    try:
        return project_service.assert_style_approved(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StyleApprovalRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
